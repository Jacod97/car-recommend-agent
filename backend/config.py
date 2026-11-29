"""데이터 경로와 상수."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DB_PATH = ROOT / "data" / "cars.db"
CARS_CSV = ROOT / "data" / "cars_clean.csv"
REVIEW_PATH = ROOT / "data" / "processed" / "bobaedream" / "2026-11-29.jsonl"

# LLM. 에이전트마다 OPENAI_MODEL_<이름>으로 따로 지정할 수 있다
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-nano")
REASONING_EFFORT = os.getenv("OPENAI_REASONING_EFFORT", "low")  # 추론 모델이 아니면 빈 값으로 둔다
AGENTS = ["orchestrator", "needs_analysis", "model_selection", "sql_agent", "review", "dealer"]
AGENT_MODELS = {name: os.getenv(f"OPENAI_MODEL_{name.upper()}", DEFAULT_MODEL) for name in AGENTS}

# 추천
PRICE_SEARCH_RATIO = 1.2  # 희망 가격의 1.2배까지 조회
TOP_N = 30                # 점수 계산 → 딜러로 넘기는 매물 수
PER_MODEL_TOP = 6         # 한 모델이 상위 30대를 다 차지하지 않게 모델마다 최대 6대
RECOMMEND_COUNT = 5
SAME_MODEL_MAX = 2

# 설문 차종 → 매물 차종(body)
CAR_TYPE_BODIES = {"light": ["경차"], "sedan": ["소형차", "준중형차", "중형차", "대형차"], "suv": ["SUV"]}

# 재무 (가정값. agent-design.md "정할 것")
TAKE_HOME_RATIO = 0.83      # 연봉 → 실수령
CAR_BUDGET_RATIO = 0.30     # 월 여유 중 차량비(할부 + 유지비)로 쓸 수 있는 비율
LOAN_MONTHS = 60
LOAN_RATE = 0.06            # 연 이율
TRANSFER_COST_RATIO = 0.07  # 이전비·등록비
MAINTENANCE_MONTHLY = 23    # 보험 12 + 유류 8 + 정비 3 (만원)
