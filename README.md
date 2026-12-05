# Toolshop QA

내가 만들지 않은 공개 연습 앱 [Practice Software Testing - Toolshop](https://practicesoftwaretesting.com)에서, 공식 사용자 스토리를 기준으로 테스트를 설계하고 **같은 TC를 일반판과 Bug Hunting판 두 빌드에서 실행해** 결함을 찾는 프로젝트입니다.

- 테스트 기준과 범위: [docs/test-basis.md](docs/test-basis.md)
- 1차 범위: 상품 목록 화면(검색, 필터, 정렬, 가격 범위, 페이지 이동), 상품 상세 화면(수량, 장바구니 담기)
- 결함 정답 목록은 마지막에만 대조합니다.

## 실행 환경

- Windows 11, Python 3.13, Playwright 1.65.3 (Chromium)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH="$HOME\.playwright-browsers"
.\.venv\Scripts\python.exe -m pytest -v
```

## TC 실행

`테스트케이스.xlsx`의 TC 시트를 읽어 두 빌드에서 차례로 실행하고, `results\(날짜_시간)\`에 결과표(`테스트결과.xlsx`)와 결과 요약·버그 리포트 초안(`결과.md`)을 남깁니다.

실패하거나 확인이 필요한 TC는 **단계별 캡처**가 `(빌드)\(TC 번호)\00_홈 화면 열기.png, 01_(순서).png, …, 확인 시점.png`로 남습니다. 순서마다 찍기 때문에 금방 사라지는 팝업도 기록됩니다. 결과표의 결과 칸을 누르면 그 폴더가 열립니다. 쓸 수 있는 문장은 엑셀의 '작성 방법' 시트에 있습니다.

`테스트 실행.bat`을 더블클릭하면 됩니다(끝나면 창이 멈춰서 결과를 볼 수 있음). 폴더 위치와 상관없이 실행됩니다. GitHub에서 내려받아 처음 실행하면 `.venv`를 만들고 필요한 패키지와 브라우저(Chromium)를 자동으로 설치합니다(몇 분 걸림). [Python 3.13](https://www.python.org/downloads/)만 미리 설치해 두면 됩니다. 명령어로는:

```powershell
.\.venv\Scripts\python.exe run_tests.py
```

- `builds.py`: 두 빌드의 주소
- `keywords.py`: 한국어 문장을 브라우저 동작으로 바꾸는 부분
- `run_tests.py`: 실행과 결과표 작성

브라우저가 없으면 `.\.venv\Scripts\python.exe -m playwright install chromium`을 먼저 실행합니다.

## 진행 상황

- [x] 대상 버전·범위 결정, 테스트 기준 문서 초안
- [x] 실행 환경 (두 빌드 홈 화면 열림 확인)
- [x] 사양서 검토 기록 (R-01~03, 계속 추가)
- [x] 엑셀 TC 작성 및 실행 (9개, 계속 추가)
- [ ] 결과표·버그 리포트, 정답 목록 대조
