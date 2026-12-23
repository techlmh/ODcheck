"""합성 문서로 검출 결과를 확인한다: python -m pytest -q"""
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from diff_engine import compare_words, extract_words  # noqa: E402

LINES = ["1. Plan period: 2026. 12 - 2027. 2", "2. Target: 26 schools in the district",
         "3. Deadline: January 5, 16:00", "4. Submit by internal approval"]


def page(lines, color_line=None, shift=0):
    image = Image.new("RGB", (700, 260), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=22)
    for i, line in enumerate(lines):
        draw.text((20 + shift, 20 + i * 45 + shift), line, font=font,
                  fill=(0, 0, 255) if i == color_line else "black")
    return np.array(image)


def run(new_image, tolerance=4):
    return compare_words(extract_words(page(LINES)), extract_words(new_image), tolerance)


def test_identical_and_shifted():
    assert run(page(LINES)) == []
    assert run(page(LINES, shift=7)) == []


def test_digit_change():
    changes = run(page([*LINES[:2], "3. Deadline: January 8, 16:00", LINES[3]]))
    assert [c.kinds for c in changes] == [["내용"]]


def test_color_change():
    changes = run(page(LINES, color_line=1))
    assert changes and all("색상" in c.kinds for c in changes)


def test_inserted_line_does_not_mark_following_lines():
    changes = run(page([LINES[0], "New item added here", *LINES[1:]]))
    assert [c.kinds for c in changes] == [["추가"]]


def test_deleted_line():
    changes = run(page([LINES[0], *LINES[2:]]))
    assert [c.kinds for c in changes] == [["삭제"]]
