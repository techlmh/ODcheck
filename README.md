# 📑 AI 문서 오버레이 비교기 (AI Document Diff Tool)

이 프로젝트는 두 장의 문서 이미지(초안 및 수정안)를 분석하여 **위치 정렬, 시각적 차이점 강조, 그리고 변경된 부분의 텍스트를 자동으로 추출**하는 Streamlit 기반 웹 애플리케이션입니다.

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.50+-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-5C3EE8?style=flat-square&logo=opencv&logoColor=white)

---

## ✨ 주요 기능

1.  **페이지 영역 자동 검출:** 좌우 병합 캡처에서 흰 종이 두 장을 찾아 창 테두리·스크롤바를 제외합니다. 원본·수정본을 따로 올릴 수도 있습니다.
2.  **순서 기반 대조:** 글자 조각을 읽는 순서대로 비교하므로 줄이 밀리거나 줄바꿈이 바뀌어도 따라갑니다.
3.  **변경 유형 표시:** 추가 / 삭제 / 내용 / 굵게 / 굵게 해제 / 색상.
4.  **전후 비교:** 번호 상자, 확대 이미지, OCR 문구를 함께 보여줍니다.

---

## 🛠 설치 방법

### 1. 필수 시스템 도구 설치 (Tesseract-OCR)

본 프로젝트는 OCR 기능을 위해 `Tesseract-OCR` 엔진이 시스템에 설치되어 있어야 합니다.

*   **Windows:** [Tesseract installer](https://github.com/UB-Mannheim/tesseract/wiki)에서 `.exe` 파일을 다운로드하여 설치합니다. (설치 시 'Additional script data'에서 'Korean' 필히 체크)
*   **Linux (Ubuntu):**
    ```bash
    sudo apt update
    sudo apt install tesseract-ocr tesseract-ocr-kor
    ```

### 2. 파이썬 환경 설정

```bash
# 저장소 복제
git clone https://github.com/your-username/document-comparison-tool.git
cd document-comparison-tool

# 필수 라이브러리 설치
pip install -r requirements.txt
```

**requirements.txt 내용:**
```text
streamlit
opencv-python-headless
numpy
Pillow
pytesseract
```

---

## 🚀 사용 방법

1.  **애플리케이션 실행:**
    ```bash
    streamlit run ODcheck.py
    ```
2.  **이미지 업로드:**
    *   왼쪽 사이드바에서 초안과 수정안이 좌우로 합쳐진 이미지를 업로드합니다.
3.  **결과 확인:**
    *   **분석 결과 시각화 탭:** 정렬된 문서와 변경 위치 하이라이트를 확인합니다.
    *   **추출된 텍스트 탭:** 변경된 영역에서 인식된 실제 문구 리스트를 확인합니다.

---

## 📂 프로젝트 구조

*   `ODcheck.py`: 메인 Streamlit 애플리케이션 코드
*   `diff_engine.py`: 비교 엔진 (페이지 검출, 글자 분리, 대조, 유형 판정)
*   `tests/`: 검출 테스트 (`python -m pytest -q`)
*   `requirements.txt`: 필요한 파이썬 라이브러리 목록
*   `README.md`: 프로젝트 설명 문서

---

## ⚙️ 주요 알고리즘 설명

*   긴 괘선을 제거한 뒤 연결 요소를 글자 조각으로 나눕니다.
*   조각 모양을 1~2px 위치 오차를 허용해 비교하고 `difflib.SequenceMatcher`로 순서를 맞춥니다.
*   변경 구간의 잉크량과 색으로 서식 변경을 구분합니다.

---

## ⚠️ 유의 사항

*   **OCR 경로:** Windows 사용자의 경우 `ODcheck.py` 상단에서 `pytesseract.pytesseract.tesseract_cmd` 경로를 본인의 설치 경로에 맞게 수정해야 할 수 있습니다.
*   **감지하지 못하는 것:** 표 괘선·밑줄, 연한 배경색(음영·형광펜), 연회색 글자.
*   **같은 조건의 캡처:** 두 문서는 같은 배율·같은 형식(PNG 권장)이어야 합니다. 배율이 다르거나 기울어진 스캔본은 지원하지 않습니다.
*   **이미지 품질:** 해상도가 너무 낮거나 노이즈가 심한 스캔본의 경우 OCR 인식률이 떨어질 수 있습니다.

---

## 📄 라이선스

이 프로젝트는 MIT 라이선스 하에 배포됩니다. 자유롭게 수정 및 배포가 가능합니다.
