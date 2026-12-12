# 차 뭐사징? (car-recommend-agent)

중고차 목록·필터 화면에 상담 챗봇을 붙인 중고차 추천 서비스. 대화로 예산, 소득, 용도, 선호를 정리하고, 그 조건에 맞게 매물 순위를 다시 매겨 TOP5를 이유와 함께 보여준다.

- 필터처럼 딱 자르지 않는다. 가격·연식·주행거리는 기준보다 조금 넘어도 찾고, 넘은 만큼 점수를 깎는다. "절대"처럼 말한 조건만 필수 조건으로 거른다.
- 소득과 지출로 감당할 수 있는 예산과 월 한도를 계산해 추천에 반영한다.
- 모델 질문에는 리뷰·커뮤니티 글을 근거로 답한다.

## 구성

LangGraph 그래프가 에이전트 6개와 코드 도구를 상태에 따라 부른다. 자세한 구조는 [docs/structure.md](docs/structure.md)에 있다.

| 에이전트 | 하는 일 |
|---|---|
| 커뮤니케이터 | 대화하며 니즈(필수 조건, 모델 수준, 매물 수준)를 고침 |
| 재무 플래너 | 실수령·월 부담을 계산하고 예산을 판단 |
| SQL 에이전트 | 필수 조건을 조회 조건으로 바꾸고, 후보 모델을 고르고, 매물 질문에 답함 |
| 선별 에이전트 | 점수 기준을 정해 30대로 추림 |
| 추천 에이전트 | 30대에서 5대를 골라 추천 이유를 씀 |
| 리뷰 에이전트 | 리뷰 문단을 근거로 모델 질문에 답함 |

```text
backend/    FastAPI 서버, LangGraph 그래프, 에이전트, 도구, DB 조회
frontend/   화면 (브라우저 또는 Electron)
scripts/    수집(crawl*.py)과 전처리(preprocess/)
docs/       설계 문서
analysis.ipynb      매물·리뷰 분석, 매물 정제와 적정가 계산
assets/model_images/  매물 사진이 없을 때 쓰는 모델 대표 이미지
```

## 실행

Python 3.12 이상과 [uv](https://docs.astral.sh/uv/)가 필요하다.

1. 패키지를 설치한다.

   ```
   uv sync
   ```

2. 루트에 `.env`를 만들고 OpenAI API 키를 적는다.

   ```
   OPENAI_API_KEY=sk-...
   ```

   에이전트별 모델은 `OPENAI_MODEL_<에이전트 이름>`으로 바꿀 수 있다 (`backend/config.py`).

3. `data/`를 준비한다. 저장소에는 올리지 않으므로 직접 만들어야 한다 ([데이터](#데이터)).

4. 서버를 켜고 http://localhost:8000/app/ 을 연다.

   ```
   uv run uvicorn backend.api.main:app
   ```

   Electron 창으로 열려면 서버를 켠 채로 다음을 실행한다.

   ```
   cd frontend
   npm install
   npm start
   ```

## 데이터

`data/`는 용량 때문에 `.gitignore`에 넣었다. 서버는 `data/cars.db`(매물)와 `data/reviews.db`, `data/review_vectors.npy`(리뷰 검색)를 읽는다. 리뷰 DB가 없으면 리뷰 검색 없이 동작한다.

1. 수집: `scripts/crawl*.py` ([docs/crawler.md](docs/crawler.md))
2. 정제·적정가: `analysis.ipynb` → `data/cars_clean.csv`
3. 매물 DB: `uv run python scripts/preprocess/build.py` → `data/cars.db`
4. 리뷰 인덱스: `uv run python scripts/preprocess/review_index.py` → `data/reviews.db`, `data/review_vectors.npy` (임베딩 비용 약 39원)

## 문서

| 문서 | 내용 |
|---|---|
| [project.md](docs/project.md) | 문제 정의, 사용자 시나리오, 전체 구조 |
| [updated-agent-design.md](docs/updated-agent-design.md) | 에이전트 설계 |
| [structure.md](docs/structure.md) | 저장소·코드 구조 |
| [api-spec.md](docs/api-spec.md) | API 명세 |
| [mockup.md](docs/mockup.md) | 화면과 흐름 |
| [crawler.md](docs/crawler.md) | 수집기 실행 방법 |
