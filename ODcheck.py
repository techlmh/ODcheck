import difflib

import cv2
import numpy as np
import pytesseract
import streamlit as st

from diff_engine import compare_words, extract_words, line_boxes, split_pages

# Tesseract 경로 설정 (필요시)
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

st.set_page_config(page_title="스마트 문서 변동사항 탐지기", layout="wide")

COLORS = [(220, 0, 0), (0, 100, 220), (0, 150, 60), (200, 110, 0), (140, 0, 180)]


def load(file):
    data = np.frombuffer(file.getvalue(), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        st.error("이미지를 읽을 수 없습니다.")
        st.stop()
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def crop(page, box, scale=3):
    x1, y1, x2, y2 = box
    return cv2.resize(page[y1:y2, x1:x2], None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


def ocr(page, boxes):
    """줄 상자마다 OCR. 실패해도 시각 비교는 계속 보여준다."""
    try:
        return " ".join(
            pytesseract.image_to_string(
                cv2.copyMakeBorder(crop(page, b), 15, 15, 15, 15,
                                   cv2.BORDER_CONSTANT, value=(255, 255, 255)),
                lang="kor+eng", config="--psm 7").strip()
            for b in boxes)
    except (pytesseract.TesseractError, pytesseract.TesseractNotFoundError) as e:
        return f"(OCR 불가: {e})"


def mark(page, numbered_boxes):
    out = page.copy()
    for number, (x1, y1, x2, y2) in numbered_boxes:
        color = COLORS[(number - 1) % len(COLORS)]
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, str(number), (max(0, x1 - 18), y2 - 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    return out


def text_diff(a, b):
    """글자 단위 차이: ~~삭제~~ / **[추가]**"""
    parts = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            parts.append(a[i1:i2])
            continue
        if a[i1:i2].strip():
            parts.append(f" ~~{a[i1:i2].strip()}~~ ")
        if b[j1:j2].strip():
            parts.append(f" **[{b[j1:j2].strip()}]** ")
    return "".join(parts)


st.title("📑 스마트 문서 변동사항 탐지기")
st.markdown("두 문서를 **글자 순서대로 대조**해 내용·서식이 바뀐 곳만 보여줍니다.")

mode = st.sidebar.radio("입력 방식", ["좌우 병합 캡처 1장", "원본·수정본 2장"])
kinds_of_file = ["png", "jpg", "jpeg"]
pages = None
if mode == "좌우 병합 캡처 1장":
    merged = st.sidebar.file_uploader("이미지 (왼쪽 원본, 오른쪽 수정)", type=kinds_of_file)
    if merged:
        left, right, found = split_pages(load(merged))
        pages = (left, right)
        if not found:
            st.sidebar.warning("페이지 영역을 찾지 못해 가운데에서 나눴습니다.")
else:
    f1 = st.sidebar.file_uploader("원본", type=kinds_of_file)
    f2 = st.sidebar.file_uploader("수정본", type=kinds_of_file)
    if f1 and f2:
        pages = (load(f1), load(f2))

tolerance = st.sidebar.slider(
    "노이즈 허용도", 2, 10, 4,
    help="스캔본이나 JPG에서 오탐이 많으면 올리고, 작은 글자 변경을 놓치면 내리세요.")

if pages is None:
    st.info("사이드바에서 이미지를 업로드하세요.")
    st.stop()

left, right = pages
with st.spinner("분석 중..."):
    old_words, new_words = extract_words(left), extract_words(right)
    changes = compare_words(old_words, new_words, tolerance)

old_marks = [(n, b) for n, c in enumerate(changes, 1) for b in line_boxes(c.old)]
new_marks = [(n, b) for n, c in enumerate(changes, 1) for b in line_boxes(c.new)]

if changes:
    st.subheader(f"변경 {len(changes)}곳")
else:
    st.success("변경 사항이 감지되지 않았습니다.")
st.caption(f"비교한 글자 조각: 원본 {len(old_words)}개 / 수정본 {len(new_words)}개. "
           "캡처 위·아래 끝에서 잘린 줄은 추가/삭제로 보일 수 있습니다.")

c1, c2 = st.columns(2)
c1.image(mark(left, old_marks), caption="원본", width="stretch")
c2.image(mark(right, new_marks), caption="수정본", width="stretch")

for number, change in enumerate(changes, 1):
    st.markdown(f"#### {number}. {' · '.join(change.kinds)} 변경" if change.old and change.new
                else f"#### {number}. {change.kinds[0]}")
    c1, c2 = st.columns(2)
    for column, label, page, words in ((c1, "원본", left, change.old),
                                       (c2, "수정본", right, change.new)):
        column.caption(label)
        for box in line_boxes(words):
            column.image(crop(page, box))
        if not words:
            column.write("(없음)")
    old_text = ocr(left, line_boxes(change.old))
    new_text = ocr(right, line_boxes(change.new))
    if "내용" in change.kinds:
        st.markdown(f"글자 비교(OCR): {text_diff(old_text, new_text)}")
    else:
        st.markdown(f"해당 문구(OCR): {new_text or old_text}")
