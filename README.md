# 🏛️ 《명상록(Meditations)》 4D 모바일 학습 웹앱

마르쿠스 아우렐리우스의 퍼블릭 도메인 《명상록》 영어 원문을 4중 입체 학습 데이터로 정리하고, **Google Sheets**를 무료 데이터베이스·진도 백엔드로 연동하여 스마트폰에서 하루 1절씩 능동적으로 공부하는 모바일 웹앱입니다.

### 한 번에 얻는 4가지 학습 효과
1. **🇰🇷 철학·한국어 직역**: 원문의 스토아 철학적 핵심을 정확한 한국어로 체득
2. **🀄 한자 자형 분해 (3D 이미지 원리)**: 핵심 한자어의 모든 글자를 부수·조자 원리와 입체 이미지로 분해
3. **🔤 영어 어원 분석**: 라틴/그리스어 접두사·어근으로 영어 단어의 본래 물리적 이미지를 연결
4. **💻 시스템 설계 & 코딩 비유**: 예외 처리, 캐시, 아키텍처 등 개발자 멘탈 모델로 즉시 내재화

---

## 📁 프로젝트 구조

```text
meditations-study/
├── data/
│   └── meditations_curated.json  # 《명상록》 4D 큐레이션 원본 데이터 (30절, 추가 가능)
├── output/
│   └── meditations_sheets.csv    # Google Sheets 업로드용 완성 CSV
├── scripts/
│   ├── build_csv.py              # JSON -> Google Sheets CSV 변환 및 검증기 (외부 패키지 불필요)
│   └── apps_script.gs            # Google Sheets 양방향(GET/POST) 백엔드 스크립트
├── docs/
│   └── index.html                # GitHub Pages 배포용 단일 파일 모바일 학습 웹앱
└── README.md
```

---

## 🚀 1단계: 학습 데이터(CSV) 준비

이미 `output/meditations_sheets.csv` 파일에 **《명상록》 핵심 명구 30절(1~12권)**이 4D 학습 포맷으로 완성되어 있어 **별도 설치나 실행 없이 바로 2단계로 넘어가실 수 있습니다.**

추후 구절을 더 추가하거나 수정하고 싶을 때는 `data/meditations_curated.json`을 편집한 뒤 아래 명령으로 CSV를 다시 생성하면 됩니다.

```powershell
python scripts/build_csv.py
```

---

## 📊 2단계: Google Sheets + Apps Script 양방향 연동

### 1) CSV를 Google Sheets로 가져오기
1. [Google Sheets](https://sheets.google.com)에서 새 스프레드시트를 만듭니다.
2. 상단 메뉴 **[파일] → [가져오기] → [업로드]**에서 `output/meditations_sheets.csv`를 선택합니다.
3. 가져오기 위치는 **현재 시트 바꾸기**, 구분자 유형은 **자동 감지**로 불러옵니다.
4. 첫 번째 행 헤더가 아래 9개 컬럼인지 확인합니다:
   `id | en_text | ko_trans | hanja_breakdown | eng_etymology | system_analogy | completed | study_date | my_note`

### 2) Apps Script 웹 앱 배포
1. 구글 시트 상단 메뉴 **[확장 프로그램] → [Apps Script]**를 클릭합니다.
2. 기존 코드를 모두 지우고 `scripts/apps_script.gs` 파일의 내용을 전체 붙여넣은 뒤 저장(`Ctrl+S`)합니다.
3. 우측 상단 **[배포] → [새 배포]** 클릭:
   - 유형 선택(톱니바퀴): **웹 앱**
   - 다음 사용자 권한으로 실행: **나(Me)**
   - 액세스 권한이 있는 사용자: **모든 사용자(Anyone)**
4. **[배포]**를 누르고 Google 계정 권한 승인 화면이 나오면 **[고급] → [안전하지 않은 페이지로 이동] → [허용]**을 진행합니다.
5. 생성된 **웹 앱 URL** (`https://script.google.com/macros/s/.../exec`)을 복사해 둡니다.

---

## 📱 3단계: GitHub Pages 배포 및 스마트폰에서 앱처럼 쓰기

### 1) GitHub Pages 배포
1. 이 폴더를 GitHub 새 저장소(Public 또는 Pages 지원 저장소)에 푸시합니다.
2. GitHub 저장소의 **[Settings] → [Pages]**로 이동합니다.
3. **Source**: `Deploy from a branch`, **Branch**: `main` / 폴더: **`/docs`**를 선택하고 **[Save]**를 누릅니다.
4. 1~2분 뒤 `https://<내아이디>.github.io/<저장소명>/` 주소로 웹앱이 열립니다.

### 2) 구글 시트 URL 연결 (2가지 방법 중 편한 것 선택)
- **방법 A (가장 간편):** 스마트폰에서 웹앱을 열고 우측 상단 **[⚙ 설정]**을 눌러 복사해 둔 Apps Script URL을 붙여넣고 **[저장 및 불러오기]**를 누릅니다.
- **방법 B (코드에 고정):** `docs/index.html` 안의 `const DEFAULT_API_URL = "";` 부분에 URL을 직접 넣고 푸시하면 기기를 바꿔도 설정 없이 바로 연결됩니다.

### 3) 아이폰/안드로이드 홈 화면에 앱으로 추가
- **iPhone (Safari):** 웹앱 접속 → 하단 **공유 버튼(□↑)** → **홈 화면에 추가**
- **Android (Chrome):** 웹앱 접속 → 우측 상단 메뉴(⋮) → **홈 화면에 추가**

이제 홈 화면 아이콘을 누르면 주소창 없는 네이티브 앱처럼 `100dvh` 고정 다크모드 화면에서 매일 1절씩 터치로 학습하고, 완료 체크와 한 줄 메모를 구글 시트에 바로 기록할 수 있습니다.
