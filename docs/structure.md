# 저장소 구조

작성일: 2026-11-24 · 고침: 2026-11-29 (전처리를 `scripts/`로 옮김, `api/`와 `db.py` 추가, `src/carrec/`을 `backend/`로 바꿈) · 기준: `docs/project.md`와 `docs/agent-design.md`, `listing_analysis.ipynb`

## 1. 구분 기준

저장소의 Code는 System과 일회성 Code로 나눈다. System은 사용자 요청마다 실행되는 Code로, API, Agent, 도구, 이 둘을 묶는 Pipeline으로 이루어진다. Agent는 LLM(Large Language Model)을 호출하는 단계 6개이고, 도구는 LLM 없이 Code로 계산하는 단계 2개다. Pipeline은 Agent와 도구를 정해진 순서로 호출하는 Code다. 일회성 Code는 데이터를 모으고, DB를 만들고, 살펴볼 때 사람이 직접 실행하는 Code다. 수집과 전처리가 여기에 속한다.

두 쪽은 전처리가 만든 DB 파일로만 이어진다. 전처리 Script가 `data/processed/`의 출처별 `.jsonl` 파일을 읽어 DB를 만들고, System은 그 DB를 읽는다. DB의 표·열 정의는 System의 `db.py`에 두고, 전처리 Script가 이것을 import해 그 형식대로 DB를 만든다. 정의가 한 곳에만 있어야 한쪽만 바뀌어 조회가 틀어지는 일이 없다.

Import 방향은 `scripts/` → `backend/`만 허용한다. `backend/`는 `scripts/`와 Notebook을 import하지 않는다.

최상위 경로는 표 1과 같다. 최상위에는 System Code를 두지 않는다.

표 1. 최상위 경로

| 경로 | 구분 | 내용 | Git |
|---|---|---|---|
| `backend/` | System | API, Agent, 도구, Pipeline, DB 조회 | 포함 |
| `frontend/` | 화면 | API와 HTTP로만 통신하는 화면. 지금은 Electron 목업(`mockup/`, `docs/mockup.md`)만 있음 (미정: 같은 저장소에 둘지) | 포함 |
| `scripts/` | 일회성 | 수집 Script (`crawl*.py`), 전처리 (`preprocess/`) | 포함 |
| `listing_analysis.ipynb`, `review_analysis.ipynb` | 일회성 | 수집한 데이터를 분석한 Notebook | 포함 |
| `assets/model_images/` | 이미지 | 매물 사진이 없을 때 쓰는 모델 대표 이미지. 파일 이름은 `{제조사}_{모델}_{색}.jpg` 또는 `{제조사}_{모델}.jpg`(색은 API `color` 값) | 포함 |
| `data/` | 데이터 | 수집 결과(`raw/`, `processed/`)와 전처리 결과(DB) | 제외 |
| `logs/` | 로그 | 에이전트 사이에 오간 데이터(`trace.log`). 백엔드가 만듦 | 제외 |
| `docs/` | 문서 | 설계 문서 | 포함 |
| `pyproject.toml`, `uv.lock` | 설정 | 의존성, `backend` 패키지 빌드 설정 | 포함 |

## 2. backend 구조

`backend/`는 그 자체가 Package이고(`import backend`), 네 묶음과 공통 파일 다섯 개로 나눈다. 그림 1이 전체 구조다. 파일 오른쪽에는 그 파일이 하는 일을 적었고, `agents/`와 `tools/`는 `agent-design.md`의 이름을 앞에 붙였다. 파일마다의 설명은 3장부터 6장과 8장에 있고, `backend/` 밖으로 옮긴 전처리는 7장에 있다. SQL은 Structured Query Language, DB는 Database를 줄인 말이다.

그림 1. backend 구조

```text
backend/
├─ api/
│   ├─ main.py                     FastAPI 앱, 라우터 등록
│   ├─ chat.py                     POST /chat: 사용자 입력 → pipelines/turn.py
│   └─ listings.py                 GET /listings: 필터 조회 → db.py
├─ agents/
│   ├─ orchestrator.py             오케스트레이터: 사용자와 대화, 담당 Agent 정하기
│   ├─ consult/                    상담: 사용자를 상대하는 쪽
│   │   ├─ needs_analysis.py       니즈 분석: 대화를 니즈로 정리
│   │   └─ dealer.py               딜러: 5대 고르고 이유 설명
│   └─ search/                     탐색: 차와 근거를 찾는 쪽
│       ├─ model_selection.py      모델 선정: 후보 모델 고르기
│       ├─ sql_agent.py            SQL 에이전트: SQL을 써서 DB 조회
│       └─ review.py               리뷰: 모델에 대한 근거 찾기
├─ tools/
│   ├─ finance.py                  재무: 감당 가능한 예산 계산
│   └─ scoring.py                  점수 계산: 매물 순위 매기기
├─ pipelines/
│   ├─ turn.py                     사용자 입력 한 건 처리
│   └─ recommend.py                추천: 니즈 분석에서 TOP5까지
├─ db.py                           DB 표·열 정의와 조회
├─ schemas.py                      공용 데이터 형식
├─ session.py                      대화 상태 저장
├─ llm.py                          LLM 호출
├─ trace.py                        에이전트 입출력 기록
└─ config.py                       경로와 상수
```

네 묶음의 역할은 표 2와 같다.

표 2. 묶음의 역할

| 경로 | 역할 |
|---|---|
| `api/` | 화면(`frontend/`)과 HTTP로 통신함. 요청을 받아 넘기고 응답을 돌려주는 일만 하고, 추천 로직은 두지 않음 |
| `agents/` | LLM을 호출하는 단계. 파일 하나에 Agent 하나. 오케스트레이터 아래를 `consult/`와 `search/`로 나눔 |
| `tools/` | LLM 없이 Code로 계산하는 단계. 같은 입력이면 항상 같은 결과가 나옴 |
| `pipelines/` | Agent와 도구를 정해진 순서로 호출함 |

네 묶음 모두 사용자 요청마다 실행된다.

### 호출 방향

- `api/`는 `pipelines/turn.py`와 `db.py`만 호출함. `agents/`와 `tools/`를 직접 호출하지 않음
- `pipelines/`는 `agents/`와 `tools/`를 호출함. 반대 방향 호출은 없음
- `agents/`와 `tools/`는 서로 import하지 않음. Agent 파일끼리도 import하지 않음. 순서와 전달은 `pipelines/`가 맡음
- LLM은 `agents/`만 쓰고, `llm.py`를 거쳐서만 호출함
- DB는 `db.py`를 거쳐서만 읽음. 읽기 전용이며 SELECT만 허용함. LLM이 쓴 SQL은 `agents/search/sql_agent.py`만 `db.py`로 실행함
- `backend/`는 `scripts/`와 Notebook을 import하지 않음

### 미정 사항

- `frontend/`를 이 저장소에 둘지, 별도 저장소로 뺄지
- `agents/`의 구성 (다시 검토 중)

## 3. api

API는 화면이 System을 부르는 입구다. FastAPI로 만들고 `uv run uvicorn backend.api.main:app`으로 실행한다. 요청·응답 형식은 `schemas.py`에 둔다. 사용자가 여럿이므로 대화 상태는 세션 ID로 구분해 `session.py`로 저장하고 불러온다. 파일마다 하는 일은 표 3과 같다.

표 3. api의 파일

| 파일 | 하는 일 | 호출하는 곳 |
|---|---|---|
| `main.py` | FastAPI 앱을 만들고 라우터를 등록함 | |
| `chat.py` | `POST /chat`. 사용자 입력과 세션 ID를 받아 답변을 돌려줌. 챗봇 화면이 씀 | `pipelines/turn.py` |
| `listings.py` | `GET /listings`. 필터 조건으로 통합 매물 목록을 돌려줌. LLM과 SQL 에이전트를 거치지 않음. `agent-design.md` 시나리오 6의 목록 화면이 씀 | `db.py` |

## 4. agents

Agent는 LLM을 호출해 입력을 정해진 형식의 출력으로 바꾸는 단계 하나다. `agent-design.md`의 "에이전트" 표에 있는 6개를 파일 하나씩으로 옮긴다.

`orchestrator.py`는 사용자와 직접 대화하는 하나뿐인 Agent라 `agents/` 바로 아래에 둔다. 나머지 5개는 무엇을 상대하는지로 나눈다. `consult/`(상담)는 사용자의 말을 이해하고 결과를 사용자에게 설명하는 쪽이고, `search/`(탐색)는 차와 근거를 찾는 쪽이다.

Agent 설명에는 `agent-design.md`의 용어를 그대로 쓴다. 뜻은 표 4와 같다.

표 4. Agent 설명에 쓰는 용어

| 용어 | 뜻 | 예 |
|---|---|---|
| 매물 | 판매처에 올라온 차 한 대 | |
| 모델 | 차 이름 단위의 구분. 한 모델에 매물이 여러 대 있음 | 쏘렌토, 그랜저 |
| 니즈 | 대화에서 뽑은 사용자의 요구. 아래 세 종류로 나뉨 | |
| 필수 조건 | 매물을 거르는 조건. 맞지 않는 매물은 결과에서 빠짐 | 디젤 제외, 사고차 제외 |
| 모델 수준 니즈 | 후보 모델을 고르는 기준. 같은 모델이면 매물마다 같아서 순위에는 쓰지 않음 | 승차감, 실내 공간, 디자인 |
| 매물 수준 니즈 | 매물의 순위를 매기는 기준. 항목, 목표, 중요도로 이루어짐 | 가격 2,500만원 근처, 주행거리 적을수록, 무사고 |
| 후보 모델 | 모델 수준 니즈에 맞아 조회 대상으로 삼는 모델 | 카니발, 쏘렌토, 싼타페, 스포티지 |
| 거절한 매물 | 추천받았지만 사용자가 마음에 들어 하지 않은 매물. 다음 추천에서 빠짐 | |
| TOP5 | 사용자에게 보여주는 추천 매물 5대 | |

파일마다 하는 일은 표 5와 같다. 예는 `agent-design.md`의 시나리오에서 가져왔고, 숫자는 그 문서가 밝힌 대로 설명용 예시다.

표 5. agents의 파일

| 파일 | 하는 일 | 입력 → 출력 | 예 |
|---|---|---|---|
| `orchestrator.py` (오케스트레이터) | 사용자와 직접 대화함. 추천에 필요한데 아직 모르는 정보를 한 번에 하나씩 묻고, 추천에 대한 반응이나 매물·모델 질문이면 담당 Agent를 정함. 담당 Agent가 낸 결과와 재무 계산 결과를 사용자에게 전함 | 사용자 입력 → 다음 질문 또는 담당 Agent | "예산은 어느 정도 생각하세요?"라고 물음. "2번 차 사고 이력 괜찮아?" → SQL 에이전트. "쏘렌토 하이브리드 실연비 어때?" → 리뷰 |
| `consult/needs_analysis.py` (니즈 분석) | 지금까지의 대화 전체를 읽고 니즈 세 종류로 정리함. 사용자가 추천을 거절하면 기존 니즈를 고치지 않고 대화 전체로 처음부터 새로 만들고, 거절한 매물도 함께 뽑음 | 대화 → 필수 조건, 모델 수준 니즈, 매물 수준 니즈, 거절한 매물 | "아이 둘이랑 주말에 장거리" → 모델 수준 니즈 "넓은 2열, 장거리 편안함", 매물 수준 니즈 "가격 2,500만원 근처, 연비 좋을수록, 무사고". "다 너무 커. 주차가 힘들 것 같아" → 모델 수준 니즈 "중형 이하, 2열 공간은 유지" |
| `consult/dealer.py` (딜러) | 상위 30대에서 5대를 골라 추천 이유와 함께 보여줌. 같은 모델은 많아야 2대(후보 모델이 1~2개면 늘림) | 상위 30대 + 니즈 → TOP5 + 설명 | 모델을 섞은 TOP5와 매물마다의 추천 이유 |
| `search/model_selection.py` (모델 선정) | 모델 수준 니즈에 맞는 후보 모델을 고름. 모델의 제원은 `sql_agent.py`가 조회한 결과를, 근거는 `review.py`가 찾은 내용을 참고하며, 전달은 `pipelines/`가 맡음 | 모델 수준 니즈 → 후보 모델 | "넓은 2열, 장거리 편안함" → 카니발, 쏘렌토, 싼타페, 스포티지 |
| `search/sql_agent.py` (SQL 에이전트) | LLM에게 매물 DB와 제원 DB의 표·열 설명을 주고 요청에 맞는 SQL을 쓰게 한 뒤, 그 SQL을 실행해 결과를 돌려줌. 추천에서는 필수 조건 문장을 조건마다 WHERE 조건식으로 쓰게 하고(조건식마다 매물 수를 세어 0대나 오류면 다시 쓰게 함) 후보 모델·가격 범위를 붙여 매물을 가져오고, 질문에서는 매물의 사고 이력이나 적정가 같은 내용을 가져옴. 만든 SQL은 대화 상태에 저장하고, 니즈가 바뀌지 않으면 다시 씀 | 니즈 또는 질문 → 조회 결과 (추천에서는 매물 수백 대) | 필수 조건 "디젤 제외, 사고차 제외"와 후보 모델 4개에 맞는 매물. "2번 차 사고 이력 괜찮아?" → 성능점검 단순교환 무사고, 보험 사고 1건(범퍼 47만원), 정보 없는 기간 있음 |
| `search/review.py` (리뷰) | 모델 하나에 대해 리뷰·커뮤니티 글에서 근거를 찾아 요약하고 출처를 붙임. 글은 리뷰 벡터 인덱스와 웹에서 찾음 | 모델 + 주제 → 근거 요약, 출처 | 쏘렌토 하이브리드, 연비 → 근거 요약 + 출처(보배드림, 유튜브, 시승기) |

### 특이사항

- `search/sql_agent.py`: LLM에게 줄 표·열 설명은 `db.py`의 정의에서 가져오고, 만든 SQL은 `db.py`로 실행함. SELECT 검사도 `db.py`가 맡음
- `search/review.py`: 리뷰 벡터 인덱스를 검색하는 함수를 이 파일 안에 둠

## 5. tools

도구는 LLM 없이 Code로 계산하는 단계다. 같은 입력이면 항상 같은 결과가 나온다. `agent-design.md`의 "도구" 표에 있는 2개를 파일 하나씩으로 옮긴다. 파일마다 하는 일은 표 6과 같다.

표 6. tools의 파일

| 파일 | 하는 일 | 입력 → 출력 | 예 |
|---|---|---|---|
| `finance.py` (재무) | 사용자의 소득과 지출로 감당할 수 있는 차값을 계산함. 실수령, 한도, 할부, 유지비를 계산하고, 할부와 유지비가 월 여유를 넘으면 예산이 무리라는 결과와 감당 가능한 차값을 돌려줌 | 재무 정보(소득, 고정 지출, 희망 예산) → 예산 상한, 월 한도 | 연봉 4천만원, 예산 2,500만원 → 감당 가능, 월 한도 60만원. 월 여유 70만원, 예산 3천만원 → 무리, 감당 가능 차값 약 1,200만원 |
| `scoring.py` (점수 계산) | SQL 에이전트가 가져온 매물을 매물 수준 니즈에 가까운 순으로 줄 세워 상위 30대를 남김 | 매물 + 니즈 → 상위 30대 | "가격 2,500만원 근처, 연비 좋을수록, 무사고"에 가까운 순 |

### 미정 사항

`agent-design.md`의 "정할 것"에 있는 항목이다.

- `scoring.py`: 매물 수준 니즈의 목표에 가까운 정도를 계산하는 방법
- `scoring.py`: 딜러에 넘길 상위 매물 수 (30대 제안)
- `finance.py`: 월 여유 중 차량비로 쓸 수 있는 비율

## 6. pipelines

Pipeline은 Agent와 도구를 정해진 순서로 호출한다. `agent-design.md`의 흐름은 추천, 피드백, 질문 세 개인데, 여러 단계를 순서대로 묶는 것은 추천뿐이라 파일은 두 개다. 피드백은 거절한 매물을 빼고 추천을 다시 실행하는 것이고, 질문은 Agent 하나를 호출하는 것이라 `turn.py`가 맡는다. 파일마다 하는 일은 표 7과 같다.

표 7. pipelines의 파일

| 파일 | 하는 일 | 입력 → 출력 | 예 |
|---|---|---|---|
| `turn.py` | 사용자 입력 한 건을 받아 `orchestrator.py`를 호출함. 설문(`profile`)을 보낸 턴은 오케스트레이터 없이 바로 `recommend.py`를 실행함. 추천이나 재추천이면 `recommend.py`를 실행함. 매물 질문이면 `sql_agent.py`를, 모델 질문이면 `review.py`를 호출하고, 그 결과를 오케스트레이터가 사용자에게 전함. 화면이 호출하는 진입점 | 사용자 입력 + 대화 상태 → 답변 | 시나리오 4 (특정 매물 질문), 시나리오 5 (모델 질문), 시나리오 6 (살 차 기준이 정해진 사용자) |
| `recommend.py` (추천, 피드백) | 오케스트레이터가 모은 대화로 TOP5를 만듦. 순서는 니즈 분석 → 재무 → 모델 선정(SQL 에이전트의 제원 조회와 리뷰 참고) → SQL 에이전트(매물 조회) → 점수 계산 → 딜러. 재무의 결과가 예산 무리이면 딜러까지 가지 않고 오케스트레이터가 사용자에게 선택을 물음. 재추천일 때는 거절한 매물을 결과에서 뺌 | 대화 → TOP5 + 추천 이유 | 시나리오 1 (뭘 살지 모르는 사용자의 첫 대화), 시나리오 2 (마음에 안 들 때), 시나리오 3 (예산이 무리일 때) |

## 7. scripts/preprocess (일회성)

전처리는 수집 결과를 System이 읽는 데이터로 바꾼다. 사용자 요청을 처리할 때가 아니라 수집 후에 사람이 따로 실행하므로 System이 아니라 `scripts/preprocess/`에 둔다. 만드는 DB의 표·열은 `backend.db`의 정의를 import해 그대로 따른다. 만드는 데이터는 `project.md`의 "데이터" 상자에 있는 "매물 DB (통합)", "제원 DB", "리뷰 벡터 인덱스"다. 파일마다 하는 일은 표 8과 같다.

표 8. preprocess의 파일

| 파일 | 하는 일 | 입력 → 출력 | 예 |
|---|---|---|---|
| `normalize.py` | 출처마다 다른 항목 이름, 단위, 값의 표기를 한 형식으로 맞춰 매물을 한 표로 합침. 사고 여부의 기준도 하나로 맞춤. `listing_analysis.ipynb` 1절의 함수 `hyundai`, `kia`, `heydealer`가 하는 일을 맡음 | `data/processed/`의 출처별 매물 → 매물 DB (통합) | 가격: 현대는 문자열 "2,490만원", 기아는 원 단위, 헤이딜러는 만원 단위 → 만원 단위 |
| `car_models.py` | 출처마다 다른 모델명을 하나로 맞추고, 모델마다 차종과 제원을 정리함 | 출처별 매물, 표시연비 데이터 → 제원 DB | 헤이딜러의 "디 올 뉴 그랜저 하이브리드(GN7)"와 현대·기아의 "그랜저"를 같은 모델로 묶음 |
| `fair_price.py` | 매물마다 비슷한 차와 비교한 적정가를 계산해 매물 DB에 더함. `sql_agent.py`가 조회함 | 매물 DB → 매물별 적정가 | |
| `review_index.py` | 리뷰·커뮤니티 글을 `agents/search/review.py`가 검색할 수 있는 형태로 만듦 | `data/processed/`의 리뷰·커뮤니티 글 → 리뷰 벡터 인덱스 | |
| `build.py` | 위 네 파일을 순서대로 실행함. 지금은 매물 분석 결과(`data/cars_clean.csv`)로 매물 DB(`data/cars.db`)를 바로 만듦. 매물 사진 주소도 넣음(케이카·헤이딜러는 정리된 수집 결과, 현대·엔카는 상세 페이지 원본). 실행: `uv run python scripts/preprocess/build.py` |
| `model_images.py` | 기아 인증중고차의 공식 모델 이미지(모델·색별)를 받아 줄여서 `assets/model_images/`에 둠. 기아 매물 사진은 장당 4MB라 카드에 대신 씀. 실행: `uv run python scripts/preprocess/model_images.py` | | |

### 특이사항

- 리뷰·커뮤니티 수집은 `crawl_bobaedream.py`, `crawl_youtube.py`, `crawl_clien.py`, `crawl_test_drive.py`에서 출처별로 실행함 ([crawler.md](crawler.md))
- `sql_agent.py`가 쓰는 SQL은 이 묶음이 만든 표를 조회함. 값의 표기와 모델명이 `normalize.py`와 `car_models.py`에서 통일되어 있어야 조건이 맞게 걸림

### 미정 사항

- `normalize.py`: 출처마다 다른 사고 여부를 하나로 맞추는 기준
- `fair_price.py`: 적정가를 계산하는 방법
- DB 형식(SQLite 등)과 `data/` 아래 저장 경로

## 8. 공통 파일

`backend/` 바로 아래에 두고 여러 묶음이 함께 쓰는 파일이다. 표 9와 같다.

표 9. 공통 파일

| 파일 | 하는 일 | 쓰는 곳 |
|---|---|---|
| `db.py` | 매물 DB와 제원 DB의 표·열 정의, DB 연결, 조회 함수를 둠. 읽기 전용이며 SELECT만 실행함 | `api/listings.py`, `agents/search/sql_agent.py`, `scripts/preprocess/` (표 정의만) |
| `schemas.py` | 여러 묶음이 주고받는 데이터 형식을 정의함. `Listing`은 매물 한 대, `CarModel`은 모델 하나의 차종과 제원, `Needs`는 필수 조건 · 모델 수준 니즈 · 매물 수준 니즈. API의 요청·응답 형식도 둠 | 네 묶음 전부 |
| `session.py` | 사용자마다의 대화 상태를 저장하고 불러옴: 대화 내용, 현재 니즈, SQL 에이전트가 만든 SQL, 보여준 TOP5, 거절한 매물. 세션 ID로 사용자를 구분함. `project.md`의 "프로필 · 대화 · 피드백"에 해당함 | `api/`, `pipelines/` |
| `llm.py` | LLM을 호출하는 함수를 둠 | `agents/` |
| `trace.py` | 에이전트마다 입력과 출력, SQL, 점수 상위를 콘솔과 `logs/trace.log`에 남김. 어느 단계가 잘못했는지 볼 때 씀. `TRACE=0`이면 끔 | `llm.py`, `pipelines/`, `agents/search/sql_agent.py` |
| `config.py` | 데이터 경로와 상수(상위 매물 수 등)를 둠 | 네 묶음 전부 |
