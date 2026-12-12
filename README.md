<div align="center">

<img src="assets/readme/logo.svg" width="88" alt="차 뭐사징? 로고" />

# 차 뭐사징?

### 대화할수록 나에게 맞게 순위가 바뀌는 중고차 추천 에이전트

**뭘 살지 모르겠다면, 필터 대신 대화로 찾아보세요.**

[![매물](https://img.shields.io/badge/%EB%A7%A4%EB%AC%BC-11%2C192%EB%8C%80-2f5bea?style=flat-square)](#데이터)
[![에이전트](https://img.shields.io/badge/%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8-6%EA%B0%9C-2f5bea?style=flat-square)](#동작-방식)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#빠른-시작)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](backend/api)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)](backend/graph.py)
[![OpenAI](https://img.shields.io/badge/GPT--5.4-mini%20%C2%B7%20nano-412991?style=flat-square&logo=openai&logoColor=white)](#자주-묻는-질문)
[![Electron](https://img.shields.io/badge/Electron-47848F?style=flat-square&logo=electron&logoColor=white)](frontend)

[왜 만들었나요](#왜-만들었나요) · [빠른 시작](#빠른-시작) · [무엇이 다른가요](#무엇이-다른가요) · [동작 방식](#동작-방식) · [데이터](#데이터) · [자주 묻는 질문](#자주-묻는-질문) · [문서](#문서)

<code>uv run uvicorn backend.api.main:app</code>

<br />

<img src="assets/readme/home.png" alt="차 뭐사징? 홈 화면: 왼쪽은 매물 검색, 오른쪽은 AI 상담" width="1200" />

<br />

</div>

---

## 왜 만들었나요

중고차 플랫폼은 대부분 **조건으로 걸러서** 매물을 보여 줍니다. 가격, 연식, 주행거리, 차종을 고르면 그 범위에 드는 매물만 남습니다. 차 뭐사징?은 이 방식이 차를 고르는 일과 맞지 않는 두 가지 지점에서 출발했습니다.

**1. 차의 조건만 있고, 사는 사람의 형편은 없습니다.**
어떤 차가 맞는지는 차만 봐서는 정할 수 없습니다. 같은 가격의 차라도 소득, 매달 나가는 돈, 모아 둔 돈에 따라 누구에게는 적당하고 누구에게는 무리입니다. 제대로 추천하려면 사는 사람의 재정 상황을 함께 알아야 하는데, 필터에는 그것을 넣을 칸이 없습니다.

**2. 딱딱한 필터는 생각을 한 줄로 가둡니다.**
사람은 조건마다 선을 긋고 그 안에서만 고르지 않습니다. 정해 둔 예산을 조금 넘더라도 그 이상의 값을 하는 차라면 다시 생각해 보고, 하나를 양보해 다른 하나를 얻기도 합니다. 필터는 선 밖의 매물을 아예 지워 버려서 이런 저울질을 해 볼 기회조차 남기지 않습니다. 실제로 차를 사려던 사람 가운데 처음 마음먹은 모델을 산 사람은 21%뿐이었습니다(컨슈머인사이트). 결정은 고르는 동안 계속 바뀝니다.

그래서 필터 대신 대화를 택했습니다. 현대·기아 인증중고차, 헤이딜러, 엔카, 케이카의 매물 11,192대를 한곳에 모으고, 그 옆에 상담 에이전트를 두었습니다. 에이전트는 예산뿐 아니라 소득과 지출, 누가 어디에 타는지를 물어 감당할 수 있는 선을 계산합니다. 조건은 매물을 지우는 선이 아니라 순위를 매기는 기준으로 쓰기 때문에, 기준을 조금 넘어도 그만한 값을 하는 매물은 후보에 남습니다. 꼭 지켜야 한다고 말한 조건만 거릅니다. 마음에 안 드는 점을 말할수록 순위가 다시 매겨집니다.

> [!NOTE]
> 매물·리뷰 데이터(`data/`)는 용량 때문에 저장소에 들어 있지 않습니다. 처음 실행하기 전에 [데이터 준비](#데이터-준비)를 먼저 해 주세요.

## 빠른 시작

Python 3.12 이상, [uv](https://docs.astral.sh/uv/), OpenAI API 키가 필요합니다.

```bash
uv sync
echo "OPENAI_API_KEY=sk-..." > .env
uv run uvicorn backend.api.main:app
```

브라우저에서 **http://localhost:8000/app/** 을 열면 됩니다. 데스크톱 창으로 보려면 서버를 켠 채로 `cd frontend && npm install && npm start`를 실행하세요.

### 상담 흐름

AI 상담은 **상담 정보 입력**에서 시작합니다. 희망 가격, 연봉·고정 지출·선수금, 연령대, 차종, 용도를 받고, 이 내용으로 바로 첫 추천을 보여 줍니다. 그다음부터는 대화로 마음에 안 드는 점을 말하거나 궁금한 모델을 물으며 추천을 다듬습니다.

<div align="center">
  <img src="assets/readme/consult.png" alt="상담 정보 입력 화면: 희망 가격, 재무 정보, 연령대, 차종, 주 용도" width="520" />
  <br />
  <sub><b>① 상담 정보 입력</b> · 모든 항목은 선택이고, 입력 없이 바로 시작할 수도 있습니다.</sub>
  <br /><br />
  <img src="assets/readme/chat.png" alt="상담 화면: 왼쪽 상담 목록, 가운데 대화, 오른쪽 추천 매물 5대와 추천 이유" width="1200" />
  <br />
  <sub><b>② 상담</b> · 대화하는 동안 오른쪽 매물이 추천 순으로 바뀌고, 매물마다 추천 이유가 붙습니다.</sub>
</div>

## 무엇이 다른가요

<table>
<tr>
<td width="50%" valign="top">

#### 지갑 사정까지 보는 예산

연봉, 월 고정 지출, 선수금으로 한 달에 쓸 수 있는 돈을 구합니다. 할부와 유지비가 그 30%를 넘으면 무리라고 먼저 말해 줍니다.

</td>
<td width="50%" valign="top">

#### 딱 자르지 않는 기준

"3,000만원 이하"라고 해도 3,000만원에서 끊지 않습니다. 가격·주행거리는 기준의 20%, 연식은 1년까지 넓혀 찾고, 넘은 만큼만 점수를 깎습니다. "절대"처럼 말한 조건만 딱 거릅니다.

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### 말할수록 다시 매기는 순위

"이 차는 너무 오래됐어"라고 하면 그 이유를 반영해 다시 추천합니다. 이번 대화에서 바뀐 것만 다시 계산하므로 처음부터 다시 찾지 않습니다.

</td>
<td width="50%" valign="top">

#### 근거가 있는 답

모델이 궁금하면 커뮤니티 리뷰 문단을 찾아 출처와 함께 답합니다. 금액 계산과 매물 조회는 LLM이 아니라 코드가 맡아서 숫자를 지어내지 않습니다.

</td>
</tr>
</table>

## 동작 방식

```mermaid
flowchart LR
    U(["사용자<br/>설문 · 대화 · 필터"])
    C["커뮤니케이터<br/>대화를 니즈로 정리"]
    R{"라우터<br/>무엇이 바뀌었나"}
    F["재무 플래너<br/>예산 · 월 한도"]
    S["SQL 에이전트<br/>조건 · 후보 모델"]
    SH["선별 에이전트<br/>점수로 30대"]
    P["추천 에이전트<br/>5대 + 이유"]
    V["리뷰 에이전트<br/>리뷰 근거 답변"]

    U --> C --> R
    R -- "예산 · 조건 · 선호" --> F --> S --> SH --> P
    R -- "모델 질문" --> V
    P -.->|"추천"| U
    V -.->|"답변"| U
```

매 턴 커뮤니케이터가 대화를 **필수 조건**(꼭 지킬 것), **모델 수준 니즈**(어떤 차인지), **매물 수준 니즈**(어떤 매물인지)로 정리합니다. 라우터는 LLM 없이 코드로 이전 상태와 비교해, 바뀐 것부터 다시 계산합니다. 연봉이 바뀌면 재무부터, 연식·주행거리 같은 매물 선호만 바뀌면 선별부터, 싫은 매물만 말하면 점수를 다시 매겨 추천만 새로 합니다.

<details>
<summary><strong>에이전트 6개 자세히</strong></summary>

<br />

| 에이전트 | 하는 일 | 모델 |
|---|---|---|
| 커뮤니케이터 | 대화를 읽고 의도를 파악해 니즈를 고침. 잡담과 되묻기는 직접 답함 | gpt-5.4-mini |
| 재무 플래너 | 실수령과 월 부담을 계산 도구로 구하고 예산을 판단 | gpt-5.4-mini |
| SQL 에이전트 | 필수 조건을 조회 조건으로 바꾸고, 리뷰를 보고 후보 모델을 고름. 매물 질문에 답함 | gpt-5.4-mini |
| 선별 에이전트 | 점수 기준(항목별 비중, 선호 연료 등)을 정함. 30대는 코드가 계산 | gpt-5.4-nano |
| 추천 에이전트 | 30대에서 5대를 골라 추천 이유를 씀 | gpt-5.4-mini |
| 리뷰 에이전트 | 찾은 리뷰 문단만 근거로 모델 질문에 답함 | gpt-5.4-nano |

숫자가 사용자에게 바로 보이는 단계는 mini를, 숫자를 직접 다루지 않는 단계는 nano를 씁니다.

</details>

<details>
<summary><strong>API</strong></summary>

<br />

| 메서드 | 경로 | 내용 |
|---|---|---|
| `POST` | `/chat` | 메시지·설문·화면 필터를 보내고 답변과 추천을 받음 |
| `POST` | `/chat/stream` | 같은 요청. 진행 단계를 SSE로 먼저 보냄 |
| `GET` | `/chat/sessions` | 상담 목록 |
| `GET` | `/chat/sessions/{id}` | 상담 이력 |
| `GET` | `/listings` | 필터로 매물 목록 조회 (LLM 없음) |

요청·응답 형식은 [API 명세](docs/api-spec.md)에 있습니다.

</details>

## 데이터

| 출처 | 매물 |
|---|---:|
| 케이카 | 4,288 |
| 헤이딜러 | 2,683 |
| 현대 인증중고차 | 1,859 |
| 엔카 | 1,228 |
| 기아 인증중고차 | 1,134 |
| **합계** | **11,192** |

출처마다 다른 모델 이름은 모델 사전(260개 모델)으로 하나로 맞추고, 매물마다 적정가와 사고 여부를 붙였습니다. 리뷰는 보배드림 글을 문단으로 나눠 모델 태그를 달고 임베딩했습니다.

### 데이터 준비

```bash
# 1. 매물 수집 (자세한 옵션은 docs/crawler.md)
uv run playwright install chromium
uv run scripts/crawl.py all              # 현대·기아 인증중고차, 헤이딜러
uv run scripts/crawl_encar_kcar.py all   # 엔카, 케이카

# 2. analysis.ipynb 실행 → 정제와 적정가 계산 → data/cars_clean.csv

# 3. 매물 DB → data/cars.db
uv run python scripts/preprocess/build.py

# 4. 리뷰 인덱스 → data/reviews.db, data/review_vectors.npy (임베딩 비용 약 39원)
uv run python scripts/preprocess/review_index.py
```

## 자주 묻는 질문

<details>
<summary><strong>상담 한 번에 비용이 얼마나 드나요?</strong></summary>

<br />

추천까지 한 번 도는 데 약 16원이 들었습니다 (gpt-5.4-mini·nano, 2026년 12월에 한 번 측정). 호출마다 토큰 수와 비용이 `logs/usage.jsonl`에 남고, 합계는 다음 명령으로 볼 수 있습니다.

```bash
uv run python -m backend.usage
```

</details>

<details>
<summary><strong>다른 모델을 쓰고 싶어요.</strong></summary>

<br />

`.env`에 적으면 됩니다.

| 키 | 기본값 | 의미 |
|---|---|---|
| `OPENAI_MODEL` | `gpt-5.4-nano` | 따로 정하지 않은 에이전트의 모델 |
| `OPENAI_MODEL_<에이전트>` | 커뮤니케이터·재무·SQL·추천은 `gpt-5.4-mini` | 에이전트별 모델. 예: `OPENAI_MODEL_SQL_AGENT` |
| `OPENAI_REASONING_EFFORT` | `low` | 추론 강도. 추론 모델이 아니면 빈 값 |
| `OPENAI_TIMEOUT` | `90` | LLM 응답 제한 시간(초) |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | 리뷰 검색 임베딩 모델 |

새 모델을 쓰면 비용 계산용 단가(`PRICES`)도 `backend/config.py`에 넣어 주세요. 추천 대수, 허용 범위, 할부 이율 같은 기준값도 같은 파일에 있습니다.

</details>

<details>
<summary><strong>상담 중에 "잠시 후 다시 시도해 주세요"가 나와요.</strong></summary>

<br />

LLM 호출이 실패한 경우입니다. 서버 로그에서 원인을 확인하세요. 흔한 원인은 API 키 오류, 지원이 끝난 모델(404), 90초를 넘긴 응답입니다. 모델 문제라면 위의 `OPENAI_MODEL_<에이전트>`로 바꾸면 됩니다.

</details>

<details>
<summary><strong>에이전트가 어떤 판단을 했는지 보고 싶어요.</strong></summary>

<br />

`logs/trace.log`에 턴마다 에이전트 사이에 오간 입력과 출력이 남습니다. 끄려면 `TRACE=0`으로 서버를 켜세요.

</details>

<details>
<summary><strong>상담 내용은 저장되나요?</strong></summary>

<br />

지금은 서버 메모리에만 있어서, 서버를 다시 켜면 사라집니다.

</details>

<details>
<summary><strong>리뷰 인덱스 없이도 돌아가나요?</strong></summary>

<br />

돌아갑니다. 추천은 그대로 하고, 모델 질문에는 리뷰를 찾지 못했다고 답합니다.

</details>

## 문서

- [문제 정의와 시나리오](docs/project.md): 왜 만들었는지, 사용자가 어떻게 쓰는지.
- [에이전트 설계](docs/updated-agent-design.md): 에이전트별 도구·입력·출력과 전체 흐름.
- [저장소 구조](docs/structure.md): 폴더와 파일마다 하는 일, 호출 방향.
- [API 명세](docs/api-spec.md): 요청·응답 형식과 오류 코드.
- [화면과 흐름](docs/mockup.md): 홈, 내차사기, 설문, 상담 화면.
- [수집기](docs/crawler.md): 매물·리뷰 수집 방법과 공통 항목.

<details>
<summary><strong>프로젝트 구조</strong></summary>

<br />

```
car-recommend-agent/
├─ backend/
│   ├─ api/                # FastAPI 앱 · /chat · /listings
│   ├─ graph.py            # LangGraph 그래프: 커뮤니케이터 → 라우터 → 노드
│   ├─ agents/             # 에이전트 6개 (LLM)
│   ├─ tools/              # 재무 · 점수 · 숫자 기준 감점 · 리뷰 검색 (코드)
│   ├─ db.py               # DB 표 정의, 조회, SQL 안전 검사
│   ├─ llm.py              # LLM 호출, 실패 처리
│   └─ config.py           # 경로, 모델, 기준값
├─ frontend/               # 홈 · 내차사기 · 설문 · 상담 화면 (브라우저 / Electron)
├─ scripts/
│   ├─ crawl*.py           # 매물·리뷰 수집
│   └─ preprocess/         # 매물 DB, 리뷰 인덱스, 모델 이미지
├─ analysis.ipynb          # 매물·리뷰 분석, 정제와 적정가 계산
├─ assets/                 # 모델 대표 이미지, README 이미지
└─ docs/                   # 설계 문서
```

</details>
