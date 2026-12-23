"""문서 이미지 비교 엔진.

처리 순서: 페이지 영역 검출 -> 글자 조각 단위 분리 -> 순서 기반 대조 -> 변경 유형 판정.
겹쳐서 빼는 방식과 달리 줄이 밀리거나 줄바꿈이 달라져도 글자 순서로 짝을 찾는다.
이미지는 모두 RGB numpy 배열이다.
"""
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import cv2
import numpy as np

INK_LEVEL = 190          # 이 값보다 어두우면 글자(잉크). 표의 연한 음영은 제외된다.
BOLD_RATIO = 1.15        # 잉크량이 15% 이상 늘거나 줄면 굵기 변경
COLOR_DISTANCE = 80      # 글자색 차이(RGB 거리)


@dataclass
class Word:
    box: tuple           # (x, y, w, h), 페이지 좌표
    mask: np.ndarray     # 0/1 잉크 마스크
    color: np.ndarray    # 잉크 평균색


@dataclass
class Change:
    kinds: list                      # 추가 / 삭제 / 내용 / 굵게 / 굵게 해제 / 색상
    old: list = field(default_factory=list)   # 원본 Word 목록
    new: list = field(default_factory=list)   # 수정본 Word 목록


def split_pages(image):
    """좌우 병합 캡처에서 흰 종이 영역 두 개를 찾는다. 실패하면 반으로 나눈다."""
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    width = gray.shape[1]
    is_paper = (gray > 250).mean(axis=0) > 0.5
    edges = np.flatnonzero(np.diff(np.r_[0, is_paper.astype(int), 0]))
    runs = [(s, e) for s, e in zip(edges[::2], edges[1::2]) if e - s > width * 0.2]
    if len(runs) >= 2:
        (a, b), (c, d) = sorted(sorted(runs, key=lambda r: r[0] - r[1])[:2])
        return image[:, a:b], image[:, c:d], True
    return image[:, :width // 2], image[:, width // 2:], False


def extract_words(page):
    """페이지를 단어 이미지 목록(읽는 순서)으로 나눈다. 표 괘선은 제거한다."""
    gray = cv2.cvtColor(page, cv2.COLOR_RGB2GRAY)
    ink = (gray < INK_LEVEL).astype(np.uint8)

    # 긴 가로/세로선(밑줄, 표 테두리)은 줄을 서로 붙여버리므로 제거
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 60), np.uint8))
    lines |= cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((40, 1), np.uint8))
    ink = ink & (1 - lines)

    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    heights = [s[cv2.CC_STAT_HEIGHT] for s in stats[1:] if s[cv2.CC_STAT_HEIGHT] >= 8]
    if not heights:
        return []
    char_h = int(np.percentile(heights, 75))

    # 단어 덩어리를 찾은 뒤 빈 열에서 잘라 글자 조각으로 만든다.
    # 단어 전체를 비교하면 글자 하나가 1px만 밀려 렌더링돼도 오탐이 난다.
    kernel = np.ones((max(3, int(char_h * 0.5)), 3), np.uint8)
    n, groups, gstats, _ = cv2.connectedComponentsWithStats(cv2.dilate(ink, kernel))

    words = []
    for i in range(1, n):
        x, y, w, h, _ = gstats[i]
        blob = ink[y:y + h, x:x + w] * (groups[y:y + h, x:x + w] == i)
        columns = np.r_[0, blob.any(axis=0).astype(int), 0]
        edges = np.flatnonzero(np.diff(columns))
        for start, end in zip(edges[::2], edges[1::2]):
            mask = blob[:, start:end]
            if mask.sum() < 3:
                continue
            _, by, _, bh = cv2.boundingRect(mask)
            mask = mask[by:by + bh]
            region = page[y + by:y + by + bh, x + start:x + end]
            words.append(Word((int(x + start), int(y + by), int(end - start), bh),
                              mask, region[mask > 0].mean(axis=0)))
    return _reading_order(words, char_h)


def _reading_order(words, char_h):
    """키 큰 조각으로 줄의 위치를 정하고, 점·쉼표는 겹치는 줄에 넣는다."""
    rows = []    # [top, bottom, words]
    for word in sorted(words, key=lambda v: (v.box[3] < char_h * 0.6, v.box[1])):
        top, bottom = word.box[1], word.box[1] + word.box[3]
        best = max(rows, key=lambda r: min(bottom, r[1]) - max(top, r[0]), default=None)
        if best and min(bottom, best[1]) - max(top, best[0]) >= 0.5 * min(bottom - top, best[1] - best[0]):
            best[2].append(word)
        else:
            rows.append([top, bottom, [word]])
    return [w for row in sorted(rows, key=lambda r: r[0])
            for w in sorted(row[2], key=lambda v: v.box[0])]


def mismatch(a, b):
    """두 마스크를 1~2px 밀어 가장 잘 맞춘 뒤, 5x5 창 안의 최대 불일치 픽셀 수."""
    if abs(a.shape[0] - b.shape[0]) > 2 or abs(a.shape[1] - b.shape[1]) > 2:
        return 99
    h, w = max(a.shape[0], b.shape[0]) + 4, max(a.shape[1], b.shape[1]) + 4
    canvas_a = np.zeros((h, w), np.uint8)
    canvas_a[2:2 + a.shape[0], 2:2 + a.shape[1]] = a
    best = None
    for dy in range(5):
        for dx in range(5):
            if dy + b.shape[0] > h or dx + b.shape[1] > w:
                continue
            canvas_b = np.zeros((h, w), np.uint8)
            canvas_b[dy:dy + b.shape[0], dx:dx + b.shape[1]] = b
            xor = canvas_a ^ canvas_b
            total = int(xor.sum())
            if best is None or total < best[0]:
                best = (total, xor)
    return int(cv2.boxFilter(best[1].astype(np.float32), -1, (5, 5), normalize=False).max())


def _color_changed(a, b):
    return np.linalg.norm(a.color - b.color) > COLOR_DISTANCE


def compare_words(old, new, tolerance=4):
    """tolerance: 5x5 창에서 이 픽셀 수 미만의 차이는 노이즈로 본다."""
    # 모양이 같은 단어에 같은 번호를 부여한 뒤 번호열을 비교한다
    samples = []

    def shape_id(word):
        for i, sample in enumerate(samples):
            if mismatch(sample.mask, word.mask) < tolerance and not _color_changed(sample, word):
                return i
        samples.append(word)
        return len(samples) - 1

    ids_old = [shape_id(w) for w in old]
    ids_new = [shape_id(w) for w in new]

    matcher = SequenceMatcher(None, ids_old, ids_new, autojunk=False)
    spans = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        last = spans[-1] if spans else None
        if last and i1 - last[1] <= 3 and _same_line(old[max(last[0], last[1] - 1):i1 + 1]) \
                and _same_line(new[max(last[2], last[3] - 1):j1 + 1]):
            last[1], last[3] = i2, j2
        else:
            spans.append([i1, i2, j1, j2])

    changes = []
    for i1, i2, j1, j2 in spans:
        before, after = old[i1:i2], new[j1:j2]
        if not before:
            changes.append(Change(["추가"], new=after))
        elif not after:
            changes.append(Change(["삭제"], old=before))
        else:
            changes.append(Change(_classify(before, after), before, after))
    return changes


def _same_line(words):
    return all(min(a.box[1] + a.box[3], b.box[1] + b.box[3]) > max(a.box[1], b.box[1]) - 6
               and -4 <= b.box[0] - a.box[0] - a.box[2] < 30
               for a, b in zip(words, words[1:]))


def _union(words):
    """조각들을 원래 배치대로 합친 마스크."""
    x = min(w.box[0] for w in words)
    y = min(w.box[1] for w in words)
    canvas = np.zeros((max(w.box[1] + w.box[3] for w in words) - y,
                       max(w.box[0] + w.box[2] for w in words) - x), np.uint8)
    for w in words:
        wx, wy, ww, wh = w.box
        canvas[wy - y:wy - y + wh, wx - x:wx - x + ww] |= w.mask
    return canvas


def _classify(before, after):
    """교체 구간이 서식만 바뀐 것인지 내용이 바뀐 것인지 판정한다."""
    a, b = _union(before), _union(after)
    # 크기가 거의 같아야 서식 변경 후보
    if abs(a.shape[0] - b.shape[0]) > 3 or abs(a.shape[1] - b.shape[1]) > 3:
        return ["내용"]
    ratio = b.sum() / a.sum()
    kinds = []
    if ratio >= BOLD_RATIO and _covers(b, a):
        kinds.append("굵게")
    elif ratio <= 1 / BOLD_RATIO and _covers(a, b):
        kinds.append("굵게 해제")
    old_color = np.average([w.color for w in before], axis=0, weights=[w.mask.sum() for w in before])
    new_color = np.average([w.color for w in after], axis=0, weights=[w.mask.sum() for w in after])
    if np.linalg.norm(old_color - new_color) > COLOR_DISTANCE:
        kinds.append("색상")
        if len(kinds) == 1 and mismatch(a, b) >= 4:
            kinds.append("내용")
    return kinds or ["내용"]


def _covers(thick, thin):
    """굵은 글자(1px 확장)가 가는 글자의 획을 대부분 덮는가."""
    h, w = max(thick.shape[0], thin.shape[0]) + 4, max(thick.shape[1], thin.shape[1]) + 4
    big = np.zeros((h, w), np.uint8)
    big[2:2 + thick.shape[0], 2:2 + thick.shape[1]] = thick
    big = cv2.dilate(big, np.ones((3, 3), np.uint8))
    best = 0.0
    for dy in range(1, 4):
        for dx in range(1, 4):
            part = big[dy:dy + thin.shape[0], dx:dx + thin.shape[1]]
            if part.shape == thin.shape:
                best = max(best, (part & thin).sum() / thin.sum())
    return best > 0.85


def line_boxes(words, pad=3):
    """변경 단어들을 줄 단위 사각형으로 묶는다."""
    boxes = []
    for x, y, w, h in (word.box for word in words):
        if boxes:
            x1, y1, x2, y2 = boxes[-1]
            if y < y2 and y + h > y1 and x >= x1:
                boxes[-1] = [x1, min(y1, y), max(x2, x + w), max(y2, y + h)]
                continue
        boxes.append([x, y, x + w, y + h])
    return [(max(0, a - pad), max(0, b - pad), c + pad, d + pad) for a, b, c, d in boxes]
