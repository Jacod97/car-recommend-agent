# 차 뭐사징? (car-recommend-agent)

> 대화할수록 **내 조건에 맞게 매물 순위가 다시 매겨지는** 중고차 추천 에이전트.
> 5개 플랫폼의 중고차 11,192대를 하나로 모으고, **LangGraph로 엮은 에이전트 6개**가 예산·용도·선호를 정리해 TOP5를 이유와 함께 보여준다.

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.2-1C3C3C?logo=langchain&logoColor=white)
![OpenAI](https://img.shields.io/badge/LLM-GPT--5.4%20mini%20%2F%20nano-412991?logo=openai&logoColor=white)
![SQLite](https://img.shields.io/badge/DB-SQLite-003B57?logo=sqlite&logoColor=white)
![Electron](https://img.shields.io/badge/UI-Electron-47848F?logo=electron&logoColor=white)
![uv](https://img.shields.io/badge/Package-uv-DE5FE9?logo=uv&logoColor=white)

---

## Demo

![홈 화면](assets/readme/home.png)

<p align="center">
  <img src="assets/readme/consult.png" alt="상담 정보 입력" width="560">
</p>

<!-- 상담 화면 캡처를 assets/readme/chat.png로 넣으면 여기에 추가 -->

현대·기아 인증중고차, 헤이딜러, 엔카, 케이카 매물을 한 화면에서 필터로 찾고, 옆의 AI 상담에서 대화로 차를 고른다. 희망 가격, 연봉·고정 지출·선수금, 연령대, 차종, 용도를 말하면 감당할 수 있는 예산을 계산하고, 그 조건에 가까운 순으로 매물을 다시 줄 세워 5대를 추천한다.

기존 필터는 3,000만원으로 정하면 3,010만원짜리 좋은 매물을 보여주지 않는다. 이 서비스는 **"절대"처럼 말한 조건만 딱 자르고**, 가격·연식·주행거리는 기준을 조금 넘어도 찾되 넘은 만큼 점수를 깎는다. 마음에 안 드는 매물을 말하면 그 이유를 반영해 다시 추천하고, 모델이 궁금하면 커뮤니티 리뷰를 근거로 답한다.

---

## 목차

- [시작하기](#시작하기)
  - [요구 사항](#1-요구-사항)
  - [설치](#2-설치)
  - [데이터 준비](#3-데이터-준비)
  - [서버 실행](#4-서버-실행)
  - [Electron 창으로 보기](#5-electron-창으로-보기-선택)
  - [비용과 로그 확인](#6-비용과-로그-확인)
  - [주요 설정](#주요-설정-env)
- [시스템 구조](#시스템-구조)
  - [API](#api)
  - [프로젝트 구조](#프로젝트-구조)
- [요약](#요약)
- [문서](#문서)

---

## 시작하기

### 1. 요구 사항

- **Python 3.12 이상** (3.13에서 개발)
- **[uv](https://docs.astral.sh/uv/)**: 패키지 설치와 실행
- **OpenAI API 키**
- Node.js: Electron 창으로 볼 때만 필요

### 2. 설치

```bash
uv sync
```

루트에 `.env`를 만들고 API 키를 적는다.

```bash
OPENAI_API_KEY=sk-...
```

### 3. 데이터 준비

`data/`는 용량이 커서 저장소에 올리지 않는다. 서버를 켜기 전에 아래 순서로 만든다.

```bash
# 1) 매물·리뷰 수집 (docs/crawler.md)
uv run playwright install chromium
uv run scripts/crawl.py all              # 현대·기아 인증중고차, 헤이딜러
uv run scripts/crawl_encar_kcar.py all   # 엔카, 케이카

# 2) analysis.ipynb 실행 → 매물 정제와 적정가 계산 → data/cars_clean.csv

# 3) 매물 DB → data/cars.db
uv run python scripts/preprocess/build.py

# 4) 리뷰 인덱스 → data/reviews.db, data/review_vectors.npy (임베딩 비용 약 39원)
uv run python scripts/preprocess/review_index.py
```

리뷰 인덱스가 없어도 서버는 돌아간다. 이때 모델 질문에는 리뷰를 찾지 못했다고 답한다.

### 4. 서버 실행

```bash
uv run uvicorn backend.api.main:app
```

브라우저에서 **http://localhost:8000/app/** 을 연다. 서버가 화면과 API를 같은 주소로 연다.

### 5. Electron 창으로 보기 (선택)

서버를 켠 채로 실행한다.

```bash
cd frontend
npm install
npm start      # http://localhost:8000/app/index.html 을 연다 (APP_URL로 바꿀 수 있음)
```

### 6. 비용과 로그 확인

```bash
uv run python -m backend.usage    # LLM·임베딩 호출의 토큰 수와 비용 합계 (logs/usage.jsonl)
```

- `logs/trace.log`: 턴마다 에이전트 사이에 오간 입력과 출력 (`TRACE=0`이면 끔)
- `logs/usage.jsonl`: LLM 호출마다 모델, 토큰 수, 비용(달러·원)

### 주요 설정 (`.env`)

| 키 | 기본값 | 의미 |
|---|---|---|
| `OPENAI_API_KEY` | (필수) | OpenAI API 키 |
| `OPENAI_MODEL` | `gpt-5.4-nano` | 따로 정하지 않은 에이전트의 모델 |
| `OPENAI_MODEL_<에이전트>` | 커뮤니케이터·재무·SQL·추천은 `gpt-5.4-mini` | 에이전트별 모델. 예: `OPENAI_MODEL_SQL_AGENT` |
| `OPENAI_REASONING_EFFORT` | `low` | 추론 강도. 추론 모델이 아니면 빈 값 |
| `OPENAI_TIMEOUT` | `90` | LLM 응답 제한 시간(초). 넘으면 503 |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | 리뷰 검색 임베딩 모델 |
| `KRW_PER_USD` | `1350` | 비용을 원으로 바꿀 때 쓰는 환율 |

검색·추천·재무 기준값(추천 대수, 허용 범위, 할부 이율 등)은 `backend/config.py`에 있다.

---

## 시스템 구조

```mermaid
flowchart TB
    UI["화면<br/>홈 · 내차사기 · AI 상담"]
    COMM["커뮤니케이터<br/>의도 파악 · 니즈 수정"]
    ROUTER{"라우터 (코드)<br/>바뀐 것부터 다시 계산"}

    subgraph REC["추천 파이프라인"]
        direction LR
        FIN["재무 플래너<br/>예산 · 월 한도"]
        SQL["SQL 에이전트<br/>조건식 · 후보 모델"]
        SHORT["선별 에이전트<br/>점수 기준 → 30대"]
        PICK["추천 에이전트<br/>TOP5 + 이유"]
        FIN --> SQL --> SHORT --> PICK
    end

    REV["리뷰 에이전트<br/>리뷰 근거 답변"]
    LIST["매물 질문 답변"]
    REPLY["잡담 · 되묻기"]

    DB[("매물 DB<br/>11,192대 · SQLite")]
    RDB[("리뷰 인덱스<br/>문단 + 임베딩")]

    UI -- "POST /chat" --> COMM --> ROUTER
    UI -- "GET /listings (필터)" --> DB
    ROUTER -- "예산 · 조건 · 선호 변경" --> REC
    ROUTER -- "모델 질문" --> REV
    ROUTER -- "매물 질문" --> LIST
    ROUTER -- "그 밖" --> REPLY
    SQL -.-> DB
    LIST -.-> DB
    REV -.-> RDB
    PICK -.-> RDB
    PICK -- "추천 5대" --> UI
```

커뮤니케이터만 매 턴 돌고, 나머지는 **라우터가 이번 턴에 바뀐 것을 보고 필요한 노드부터** 다시 돈다. 예를 들어 연봉이 바뀌면 재무부터, 매물 선호(연식·주행거리 등)만 바뀌면 선별부터, 싫은 매물만 말하면 점수를 다시 매겨 추천만 새로 한다. 계산과 조회(실수령, 월 부담, 점수, SQL 실행)는 LLM이 아니라 코드 도구가 맡아서 숫자가 틀리지 않게 한다.

### API

| 메서드 | 경로 | 내용 |
|---|---|---|
| `POST` | `/chat` | 메시지·설문·화면 필터를 보내고 답변과 추천을 받음 |
| `POST` | `/chat/stream` | 같은 요청. 진행 단계를 SSE로 먼저 보냄 |
| `GET` | `/chat/sessions` | 상담 목록 |
| `GET` | `/chat/sessions/{id}` | 상담 이력 |
| `GET` | `/listings` | 필터로 매물 목록 조회 (LLM 없음) |

요청·응답 형식은 [docs/api-spec.md](docs/api-spec.md)에 있다.

### 프로젝트 구조

```
car-recommend-agent/
├─ backend/
│   ├─ api/                # FastAPI 앱 · /chat · /listings
│   ├─ graph.py            # LangGraph 그래프: 커뮤니케이터 → 라우터 → 노드
│   ├─ agents/
│   │   ├─ communicator.py       # 대화, 니즈 수정
│   │   ├─ financial_planner.py  # 예산 판단
│   │   ├─ sql_agent.py          # 조건식, 후보 모델, 매물 질문
│   │   ├─ review.py             # 리뷰 근거 답변
│   │   └─ recommend/            # 선별(30대) · 추천(5대)
│   ├─ tools/              # 재무 · 점수 · 숫자 기준 감점 · 리뷰 검색 (LLM 없음)
│   ├─ db.py               # DB 표 정의, 조회, SQL 안전 검사
│   ├─ llm.py              # LLM 호출, 실패 처리
│   └─ config.py           # 경로, 모델, 기준값
├─ frontend/               # 홈 · 내차사기 · 설문 · 상담 화면 (브라우저 / Electron)
├─ scripts/
│   ├─ crawl*.py           # 매물·리뷰 수집
│   └─ preprocess/         # 매물 DB, 리뷰 인덱스, 모델 이미지 만들기
├─ analysis.ipynb          # 매물·리뷰 분석, 매물 정제와 적정가 계산
├─ assets/model_images/    # 매물 사진이 없을 때 쓰는 모델 대표 이미지
└─ docs/                   # 설계 문서
```

---

## 요약

| 항목 | 내용 |
|---|---|
| 목표 | 사용자도 몰랐던 구매 기준을 대화로 찾아, 감당할 수 있고 만족할 만한 중고차를 추천 |
| 데이터 | 현대·기아 인증중고차, 헤이딜러, 엔카, 케이카 매물 11,192대 · 모델 260개 · 보배드림 리뷰 |
| 입력 | 설문(희망 가격, 연봉·고정 지출·선수금, 연령대, 차종, 용도) + 자유 대화 + 목록 화면의 필터 |
| 에이전트 | 6개 (커뮤니케이터, 재무 플래너, SQL, 선별, 추천, 리뷰) · GPT-5.4 mini / nano |
| 추천 방식 | 필수 조건만 거르고, 가격·주행거리는 기준의 20%, 연식은 1년까지 넓혀 찾은 뒤 넘은 만큼 감점 → 점수 상위 30대 → 5대 |
| 재무 | 실수령(연봉의 83%)과 고정 지출로 월 여유를 구하고, 할부 + 유지비가 그 30%를 넘으면 무리로 판단 (60개월, 연 6%) |
| 스택 | FastAPI · LangGraph · OpenAI · SQLite · NumPy · Electron |

---

## 문서

| 문서 | 내용 |
|---|---|
| [project.md](docs/project.md) | 문제 정의, 사용자 시나리오 |
| [updated-agent-design.md](docs/updated-agent-design.md) | 에이전트 설계 |
| [structure.md](docs/structure.md) | 저장소·코드 구조 |
| [api-spec.md](docs/api-spec.md) | API 명세 |
| [mockup.md](docs/mockup.md) | 화면과 흐름 |
| [crawler.md](docs/crawler.md) | 수집기 실행 방법 |
