"""데이터 경로와 상수."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DB_PATH = ROOT / "data" / "cars.db"
CARS_CSV = ROOT / "data" / "cars_clean.csv"
MODEL_IMAGE_DIR = ROOT / "assets" / "model_images"  # 모델 대표 이미지: {제조사}_{모델}_{색}.webp 또는 {제조사}_{모델}.webp
REVIEW_SOURCES = [ROOT / "data" / "processed" / "bobaedream" / "2026-11-29.jsonl"]
REVIEW_DB_PATH = ROOT / "data" / "reviews.db"            # 리뷰 문단과 모델 태그 (scripts/preprocess/review_index.py)
REVIEW_VECTORS_PATH = ROOT / "data" / "review_vectors.npy"  # 같은 순서의 임베딩. 없으면 낱말 검색으로 찾는다
USAGE_LOG = ROOT / "logs" / "usage.jsonl"                # LLM 호출마다 토큰 수와 비용

# LLM. 에이전트마다 OPENAI_MODEL_<이름>으로 따로 지정할 수 있다
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-nano")
REASONING_EFFORT = os.getenv("OPENAI_REASONING_EFFORT", "low")  # 추론 모델이 아니면 빈 값으로 둔다
LLM_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "90"))           # 초. 응답이 늦으면 503으로 끝내고 세션을 푼다
AGENTS = ["communicator", "financial_planner", "sql_agent", "shortlist", "recommender", "review"]
# 니즈 고치기, 조건식 작성, 예산 근거, 추천 이유는 틀리면 사용자에게 바로 보여서 mini를 기본으로 쓴다
# (nano는 재무 근거의 숫자를 잘못 옮겨 적었다: 월 여유 16만원을 127만원으로)
AGENT_DEFAULTS = {"communicator": "gpt-5.4-mini", "financial_planner": "gpt-5.4-mini", "sql_agent": "gpt-5.4-mini",
                  "recommender": "gpt-5.4-mini"}
AGENT_MODELS = {name: os.getenv(f"OPENAI_MODEL_{name.upper()}", AGENT_DEFAULTS.get(name, DEFAULT_MODEL)) for name in AGENTS}
EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = 512

# 비용 계산 (달러, 100만 토큰당: 입력, 캐시된 입력, 출력). 2026-12-13에 OpenAI 모델 페이지에서 확인. 임베딩은 출시 때 가격
# gpt-5-mini·nano는 2026-12에 지원 종료(404)되어 5.4로 바꿈
PRICES = {
    "gpt-5.4-mini": (0.75, 0.075, 4.50),
    "gpt-5.4-nano": (0.20, 0.02, 1.25),
    "text-embedding-3-small": (0.02, 0.02, 0.0),
}
KRW_PER_USD = float(os.getenv("KRW_PER_USD", "1350"))  # 2026-10-30 1,334원 기준 어림값

# 검색과 추천
PRICE_SEARCH_RATIO = 1.2  # 검색 예산의 1.2배까지 조회
SEARCH_LIMIT = 1000       # 한 번에 가져오는 매물 수
TOP_N = 30                # 선별 → 추천으로 넘기는 매물 수
ENOUGH = 30               # 후보 모델로 찾은 매물이 이보다 적으면 후보를 넓힌다
FEW = 5                   # 이보다 적으면 사용자에게 매물이 적다고 말한다
MODEL_RETRIES = 2         # 후보 모델을 넓혀 다시 고르는 횟수
RECOMMEND_COUNT = 5
SAME_MODEL_MAX = 2        # 추천 5대 중 같은 모델 최대 대수 (모델이 적으면 늘림)
DEFAULT_WEIGHTS = {"price": 0.2, "value": 0.15, "year": 0.15, "mileage": 0.15, "accident": 0.15, "history": 0.1, "fuel": 0.1}

# 숫자 기준(가격·연식·주행거리)은 딱 자르지 않는다. 5만km 이하라고 해도 5.5만km의 좋은 매물은 추천할 수 있어야 한다.
# 검색은 이만큼 넓혀서 하고, 기준을 넘은 만큼 점수를 깎는다 (tools/limits.py). "절대"처럼 말한 기준만 필수 조건으로 자른다
SOFT_LIMIT_TOLERANCE = {"price": 0.2, "mileage": 0.2, "year": 1}  # 가격·주행거리는 기준의 비율, 연식은 햇수
SOFT_LIMIT_PENALTY = 0.15  # 허용 끝까지 넘었을 때 깎는 점수 (총점 0~1)

# 재무 (docs/updated-agent-design.md "재무 플래너 · 기준")
TAKE_HOME_RATIO = 0.83      # 연봉 → 실수령
CAR_BUDGET_RATIO = 0.30     # 차량비(할부 + 유지비)가 월 여유의 이 비율을 넘으면 무리
LOAN_MONTHS = 60
LOAN_RATE = 0.06            # 연 이율
TRANSFER_COST_RATIO = 0.07  # 이전비·등록비
MAINTENANCE_MONTHLY = 23    # 보험 12 + 유류 8 + 정비 3 (만원)
