# 저장소 구조

작성일: 2026-11-24 · 고침: 2026-12-01 (LangGraph 재설계: `agents/`를 다시 나누고 `pipelines/`를 `graph.py`로 바꿈, 모델 사전과 리뷰 인덱스 구현, `usage.py` 추가) · 기준: `docs/updated-agent-design.md`

## 1. 구분 기준

저장소의 Code는 System과 일회성 Code로 나눈다. System은 사용자 요청마다 실행되는 Code로, API, 그래프, Agent, 도구로 이루어진다. Agent는 LLM(Large Language Model)을 호출하는 단계 6개이고, 도구는 LLM 없이 Code로 계산하는 단계 4개다. 그래프는 Agent와 도구를 상태에 따라 호출하는 Code다(LangGraph). 일회성 Code는 데이터를 모으고, DB를 만들고, 살펴볼 때 사람이 직접 실행하는 Code다. 수집과 전처리가 여기에 속한다.

두 쪽은 전처리가 만든 DB 파일로만 이어진다. 전처리 Script가 `data/`의 수집 결과를 읽어 DB를 만들고, System은 그 DB를 읽는다. DB의 표·열 정의는 System의 `db.py`에 두고, 전처리 Script가 이것을 import해 그 형식대로 DB를 만든다. 정의가 한 곳에만 있어야 한쪽만 바뀌어 조회가 틀어지는 일이 없다.

Import 방향은 `scripts/` → `backend/`만 허용한다. `backend/`는 `scripts/`와 Notebook을 import하지 않는다.

최상위 경로는 표 1과 같다. 최상위에는 System Code를 두지 않는다.

표 1. 최상위 경로

| 경로 | 구분 | 내용 | Git |
|---|---|---|---|
| `backend/` | System | API, 그래프, Agent, 도구, DB 조회 | 포함 |
| `frontend/` | 화면 | API와 HTTP로만 통신하는 화면. Electron 목업 파일을 바로 둔다(`docs/mockup.md`). 2026-12-08에 `frontend/mockup/`에서 옮김 (미정: 같은 저장소에 둘지) | 포함 |
| `scripts/` | 일회성 | 수집 Script (`crawl*.py`), 전처리 (`preprocess/`) | 포함 |
| `analysis.ipynb` | 일회성 | 수집한 매물·리뷰 데이터를 분석한 Notebook. 매물 정제와 적정가 계산도 여기서 해서 `data/cars_clean.csv`를 만든다 | 포함 |
| `assets/model_images/` | 이미지 | 매물 사진이 없을 때 쓰는 모델 대표 이미지. 파일 이름은 `{제조사}_{모델}_{색}.webp` 또는 `{제조사}_{모델}.webp`(색은 API `color` 값) | 포함 |
| `data/` | 데이터 | 수집 결과(`raw/`, `processed/`), 매물 DB(`cars.db`), 리뷰 DB(`reviews.db`)와 임베딩(`review_vectors.npy`) | 제외 |
| `logs/` | 로그 | 에이전트 사이에 오간 데이터(`trace.log`), LLM 호출마다 토큰 수와 비용(`usage.jsonl`). 백엔드가 만듦 | 제외 |
| `docs/` | 문서 | 설계 문서 | 포함 |
| `pyproject.toml`, `uv.lock` | 설정 | 의존성, `backend` 패키지 빌드 설정 | 포함 |
| `code/` | 제출 | 과제 제출용 복사본(2026-12-08). `backend/`, `frontend/`, `scripts/`, `analysis.ipynb`, `assets/model_images/`, `data/cars.db`에 `requirements.txt`(서버 실행 패키지만), `README.md`(Quick Start), `.env.example`을 더함. 원본을 고치면 다시 복사해야 함 | 미정 |

## 2. backend 구조

`backend/`는 그 자체가 Package이고(`import backend`), 세 묶음과 그래프, 공통 파일로 나눈다. 그림 1이 전체 구조다. 파일 오른쪽에는 그 파일이 하는 일을 적었다. 파일마다의 설명은 3장부터 6장과 8장에 있고, `backend/` 밖의 전처리는 7장에 있다. SQL은 Structured Query Language, DB는 Database를 줄인 말이다.

그림 1. backend 구조

```text
backend/
├─ api/
│   ├─ main.py                     FastAPI 앱, 라우터 등록
│   ├─ chat.py                     POST /chat, /chat/stream: 사용자 입력 → graph.py
│   └─ listings.py                 GET /listings: 필터 조회 → db.py
├─ graph.py                        LangGraph 그래프: 커뮤니케이터 → 라우터(코드) → 다시 돌 노드. 턴 처리 진입점
├─ agents/
│   ├─ communicator.py             커뮤니케이터: 대화하고 니즈 상태 수정을 냄
│   ├─ financial_planner.py        재무 플래너: 재무 도구로 계산하고 예산을 판단
│   ├─ sql_agent.py                SQL 에이전트: 필수 조건 → 조건식, 후보 모델, 매물 질문
│   ├─ review.py                   리뷰 에이전트: 모델 질문에 리뷰 근거로 답함
│   └─ recommend/
│       ├─ shortlist.py            선별 에이전트: 점수 기준을 정해 30대로 추림
│       └─ recommender.py          추천 에이전트: 5대까지 골라 이유를 씀
├─ tools/
│   ├─ finance.py                  재무: 실수령, 월 부담, 월 부담에 맞는 차값
│   ├─ scoring.py                  점수: 기준대로 매물 줄 세우기
│   ├─ limits.py                   숫자 기준: 가격·연식·주행거리를 넓게 찾고 넘은 만큼 감점
│   └─ review_search.py            리뷰 검색: 모델 태그로 거르고 의미·주제어로 찾기
├─ db.py                           DB 표·열 정의, 검색 조건 합치기, 조회
├─ schemas.py                      API 요청 형식, 에이전트 출력 형식
├─ session.py                      상담 세션 저장 (대화, 현재 추천, 그래프 상태)
├─ llm.py                          LLM 호출, 도구 호출 반복, 실패 처리
├─ usage.py                        LLM·임베딩 호출의 토큰 수와 비용 기록
├─ trace.py                        에이전트 입출력 기록
└─ config.py                       경로, 상수, 모델과 가격
```

묶음의 역할은 표 2와 같다.

표 2. 묶음의 역할

| 경로 | 역할 |
|---|---|
| `api/` | 화면(`frontend/`)과 HTTP로 통신함. 요청을 받아 넘기고 응답을 돌려주는 일만 하고, 추천 로직은 두지 않음 |
| `graph.py` | 커뮤니케이터의 수정을 상태에 적용하고 전후를 비교해 다시 돌 노드를 정함(라우터). 노드마다 Agent와 도구를 부르고, 턴이 성공했을 때만 세션에 저장함 |
| `agents/` | LLM을 호출하는 단계. 파일 하나에 Agent 하나. 판단을 맡고, 계산과 조회는 도구로 부름 |
| `tools/` | LLM 없이 Code로 계산하는 단계. 같은 입력이면 항상 같은 결과가 나옴. Agent가 도구로 부르거나 그래프가 직접 부름 |

### 호출 방향

- `api/`는 `graph.py`와 `db.py`만 호출함. `agents/`와 `tools/`를 직접 호출하지 않음
- `graph.py`는 `agents/`와 `tools/`를 호출함. 반대 방향 호출은 없음
- `agents/`는 `tools/`를 도구로 부름. `tools/`는 `agents/`를 import하지 않음. Agent 파일끼리도 import하지 않음
- LLM은 `agents/`만 쓰고, `llm.py`를 거쳐서만 호출함. 리뷰 검색의 질의 임베딩만 `tools/review_search.py`가 직접 부름
- DB는 `db.py`를 거쳐서만 읽음. 읽기 전용이며 SELECT만 허용함. 에이전트가 쓴 조건식과 SQL도 `db.py`가 검사하고 실행함
- `backend/`는 `scripts/`와 Notebook을 import하지 않음

### 미정 사항

- `frontend/`를 이 저장소에 둘지, 별도 저장소로 뺄지
- 세션을 파일이나 DB에 저장할지 (지금은 메모리라 서버를 다시 켜면 사라짐)

## 3. api

API는 화면이 System을 부르는 입구다. FastAPI로 만들고 `uv run uvicorn backend.api.main:app`으로 실행한다. 요청·응답 형식은 `docs/api-spec.md`와 `schemas.py`를 따른다. 사용자가 여럿이므로 대화 상태는 세션 ID로 구분해 `session.py`로 저장하고 불러온다. 파일마다 하는 일은 표 3과 같다.

표 3. api의 파일

| 파일 | 하는 일 | 호출하는 곳 |
|---|---|---|
| `main.py` | FastAPI 앱을 만들고 라우터를 등록함. 목업 화면(`/app`)과 모델 대표 이미지(`/images/models`)도 같은 주소로 엶 | |
| `chat.py` | `POST /chat`, `POST /chat/stream`(진행 단계를 SSE로 먼저 보냄), 상담 목록·이력 조회. 챗봇 화면이 씀 | `graph.py` |
| `listings.py` | `GET /listings`. 필터 조건으로 통합 매물 목록을 돌려줌. LLM을 거치지 않음. 목록 화면이 씀 | `db.py` |

DB·LLM 오류(타임아웃, 거절, 잘린 응답 포함)는 503, 그 밖은 500으로 답한다(`api/__init__.py`).

## 4. agents

Agent는 LLM을 호출해 입력을 정해진 형식의 출력으로 바꾸는 단계 하나다. `updated-agent-design.md`의 에이전트 6개를 파일 하나씩으로 옮긴다. 파일마다 하는 일은 표 4와 같다. 모델은 에이전트마다 `config.py`에서 정하고 `.env`의 `OPENAI_MODEL_<이름>`으로 바꿀 수 있다.

표 4. agents의 파일

| 파일 | 하는 일 | 도구 | 모델 |
|---|---|---|---|
| `communicator.py` (커뮤니케이터) | 설문과 메시지를 읽어 의도와 니즈 상태 수정(patch)을 냄. 필수 조건은 조건 문장으로, 선호는 점수 항목에 있으면 매물 수준, 없으면 모델 수준으로 나눔. 잡담과 되묻기는 직접 답함 | 없음 | gpt-5.4-mini |
| `financial_planner.py` (재무 플래너) | 실수령과 월 부담을 도구로 계산하고 예산을 판단함. 살 여력이 없으면(월 여유 < 유지비) 부르지 않고 코드가 근거를 씀 | 재무 | gpt-5.4-mini |
| `sql_agent.py` (SQL 에이전트) | 새 필수 조건마다 WHERE 조건식을 씀. 모델 수준 니즈로 리뷰를 보고 후보 모델을 고름. 매물이 5대보다 적으면 빼 볼 조건을 고름. 매물 질문에는 SQL로 답함 | 리뷰 검색, SQL 실행 | gpt-5.4-mini |
| `recommend/shortlist.py` (선별 에이전트) | 점수 기준(가중치, 선호·기피 연료, 기준 예산, 모델당 대수)을 정함. 30대는 코드가 그 기준으로 계산함 | 점수 | gpt-5.4-nano |
| `recommend/recommender.py` (추천 에이전트) | 30대에서 5대까지 골라 이유를 씀. 선호를 채울 수 없으면 억지로 채우지 않고 말함 | 리뷰 검색 | gpt-5.4-mini |
| `review.py` (리뷰 에이전트) | 모델 질문에 찾은 리뷰 문단만 근거로 답함 | 리뷰 검색(코드가 먼저 찾음) | gpt-5.4-nano |

### 특이사항

- 에이전트의 출력은 코드가 검증한다: 조건식은 실행되는지와 괄호 짝을 보고, 후보 모델은 모델 목록에 있는 것만, 추천은 30대 안에서 5대까지·중복 없이·같은 모델 2대까지만 남긴다
- 매물이 적을 때 무엇을 제안할지는 SQL 에이전트가 고르고, 문장과 숫자는 코드가 쓴다

## 5. tools

도구는 LLM 없이 Code로 계산하는 단계다. 같은 입력이면 항상 같은 결과가 나온다. 파일마다 하는 일은 표 5와 같다.

표 5. tools의 파일

| 파일 | 하는 일 | 입력 → 출력 |
|---|---|---|
| `finance.py` (재무) | 실수령, 월 부담(할부 + 유지비), 월 부담에 맞는 차값을 계산함. 무리로 보는 선(월 여유의 30%)과 살 여력 여부도 냄. 처음 예산을 정할 때 화면에 보여 줄 계산식 값도 만듦(`explain`) | 재무 정보 → 월 여유, 무리 선에 맞춘 차값, 월 부담 |
| `scoring.py` (점수) | 기준대로 매물 점수를 매겨 상위 30대를 남김. 모델마다 대수를 제한함. 숫자 기준을 넘은 매물은 넘은 만큼 깎음 | 매물 + 기준 → 상위 30대와 요약 |
| `limits.py` (숫자 기준) | 화면 필터의 숫자 항목과 대화의 숫자 기준을 합쳐, 허용 범위까지 넓힌 검색 조건식과 넘은 정도·감점을 계산함 | 기준 + 매물 → 검색 조건식, 넘은 항목, 감점 |
| `review_search.py` (리뷰 검색) | 모델 태그로 거른 뒤 임베딩 의미 점수에 주제어 점수를 더해 문단을 찾음. 임베딩이 없으면 낱말로 찾음 | 질의 + 모델 → 리뷰 문단, 모델별 문단 수 |

## 6. graph

`graph.py`는 사용자 입력 한 건을 처리한다. 흐름과 라우팅 표는 `updated-agent-design.md`의 "흐름"을 따른다. 노드는 표 6과 같다.

표 6. 그래프의 노드

| 노드 | 하는 일 |
|---|---|
| `communicator` | 커뮤니케이터를 부르고, 수정을 적용한 전후를 비교해 이번 턴에 돌 노드를 정함(라우터) |
| `finance` | 재무 플래너. 살 여력이 없으면 근거를 답하고 멈춤 |
| `unaffordable`, `ask_budget` | 무리라는 판단 뒤 다시 확인하기, 예산을 모를 때 한 번 묻기 |
| `sql` | 새 조건식 쓰기, 후보 모델 고르기, 조건을 합쳐 세기. 0대면 제안을 답하고 멈춤 |
| `shortlist`, `rescore` | 선별 에이전트로 30대 추리기. 거절만 있으면 저장된 기준으로 코드가 다시 계산 |
| `recommend` | 추천 에이전트로 5대까지 고르고 화면 형식으로 바꿈 |
| `review`, `listing`, `reply` | 모델 질문, 매물 질문, 잡담·되묻기 |

화면 필터는 그래프 상태에 그대로 들어가 매 검색에 붙는다. 설문의 희망 가격은 코드가 상태에 넣는다. 턴이 끝까지 성공했을 때만 세션에 저장하고, 실패하면 세션을 턴 전으로 되돌린다.

## 7. scripts/preprocess (일회성)

전처리는 수집 결과를 System이 읽는 데이터로 바꾼다. 사용자 요청을 처리할 때가 아니라 수집 후에 사람이 따로 실행하므로 System이 아니라 `scripts/preprocess/`에 둔다. 만드는 DB의 표·열은 `backend.db`의 정의를 import해 그대로 따른다. 파일마다 하는 일은 표 7과 같다.

표 7. preprocess의 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `build.py` | 매물 분석 결과(`data/cars_clean.csv`)로 매물 DB(`data/cars.db`)의 `listings`, `models` 표를 만듦. 모델 사전을 적용하고 매물 사진 주소를 넣음 | `uv run python scripts/preprocess/build.py` |
| `car_models.py` | 모델 사전: 국산·수입 구분, 비어 있던 차종 채우기, 같은 모델 이름 합치기, 리뷰 글에서 모델을 찾을 별칭과 정규식. `build.py`와 `review_index.py`가 씀 | |
| `review_index.py` | 리뷰 글을 문단으로 쪼개 모델 태그를 붙이고 임베딩해 `data/reviews.db`와 `data/review_vectors.npy`를 만듦. `build.py` 다음에 실행함. 한 번 만드는 데 약 39원 | `uv run python scripts/preprocess/review_index.py` (`--dry-run`이면 태그와 예상 비용만) |
| `model_images.py` | 기아 인증중고차의 공식 모델 이미지(모델·색별)를 받아 줄여서 `assets/model_images/`에 둠 | `uv run python scripts/preprocess/model_images.py` |
| `normalize.py`, `fair_price.py` | 비어 있음. 출처별 매물 통합과 적정가 계산은 지금 `analysis.ipynb`에서 함 | |

### 특이사항

- 리뷰·커뮤니티 수집은 `crawl_bobaedream.py`, `crawl_youtube.py`, `crawl_clien.py`, `crawl_test_drive.py`에서 출처별로 실행함 ([crawler.md](crawler.md)). 지금 인덱스에는 보배드림 글만 들어 있음
- 매물 DB를 다시 만들면 리뷰 인덱스도 다시 만든다. 모델 태그가 `models` 표의 별칭으로 붙기 때문이다

## 8. 공통 파일

`backend/` 바로 아래에 두고 여러 묶음이 함께 쓰는 파일이다. 표 8과 같다.

표 8. 공통 파일

| 파일 | 하는 일 | 쓰는 곳 |
|---|---|---|
| `db.py` | 매물 표(`listings`), 모델 표(`models`), 리뷰 문단 표(`chunks`)의 정의와 조회. 화면 필터, 조건식, 후보 모델, 검색 예산, 거절 매물을 합쳐 WHERE 절을 만듦. 조건식의 괄호 짝과 위험한 문장을 검사함 | `api/`, `graph.py`, `agents/`, `tools/`, `scripts/preprocess/` (표 정의) |
| `schemas.py` | API 요청 형식(`Profile`, `Filters`, `ChatRequest`)과 에이전트 출력 형식(`CommunicatorOutput`, `FinancePlan`, `Clauses`, `Candidates`, `Criteria`, `RecommenderOutput` 등) | 전부 |
| `session.py` | 상담 세션: 대화(API 형식), 현재 추천, 그래프 상태. 세션 ID와 `chat_owner` 쿠키로 사용자를 구분함 | `api/`, `graph.py` |
| `llm.py` | OpenAI Responses API 호출. 구조화 출력, 도구 호출 반복(마지막 차례는 도구 없이 답하게 함), 90초 타임아웃, 응답이 비거나 잘리면 `LLMError` | `agents/` |
| `usage.py` | LLM·임베딩 호출마다 토큰 수와 비용(달러, 원)을 `logs/usage.jsonl`에 남기고 합계를 냄. `uv run python -m backend.usage [태그]` | `llm.py`, `tools/review_search.py`, `scripts/preprocess/review_index.py` |
| `trace.py` | 에이전트마다 입력과 출력, 조건식, 검색 결과를 콘솔과 `logs/trace.log`에 남김. `TRACE=0`이면 끔 | `llm.py`, `graph.py`, `agents/` |
| `config.py` | 데이터 경로, 에이전트별 모델, 가격과 환율, 검색·추천·재무 상수 | 전부 |
