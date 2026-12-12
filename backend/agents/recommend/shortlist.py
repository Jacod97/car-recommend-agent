"""선별 에이전트: 니즈와 재무 판단을 보고 점수 기준을 정한 뒤, 점수 도구로 매물을 30대로 추린다.

에이전트는 매물을 직접 읽지 않는다. 기준(criteria)을 정하고 score 도구로 결과 요약을 본다. 최종 30대는 코드가 그 기준으로 계산한다.
"""

from backend import db, llm
from backend.config import TOP_N
from backend.schemas import Criteria, ShortlistOutput
from backend.tools import scoring

INSTRUCTIONS = """너는 중고차 추천의 선별 에이전트다. 검색된 매물(listings_summary)을 점수 도구(score)로 줄 세워 30대로 추린다. 매물을 직접 읽지 않고 점수 기준(criteria)을 정한다.
- 점수 항목: price(기준 예산 대비 가격), value(시세 대비 싼 정도), year(연식), mileage(주행거리), accident(사고 이력), history(소유자·렌트 이력), fuel(선호 연료). weights는 0~1.
- default_criteria에서 시작해 매물 수준 니즈(needs.listing_level)에 맞게 고친다. 연비·연료 선호는 fuel 가중치와 prefer_fuels·avoid_fuels로 반영한다. 연료 값은 fuels에 있는 표기만 쓴다.
  "연비 좋은 차"면 prefer_fuels는 하이브리드(와 전기)만 넣고 fuel 가중치를 0.2 이상으로 올린다. 가솔린은 연비 선호가 아니다.
  avoid_fuels에는 니즈가 피하라고 한 연료만 넣는다(예: "디젤은 피함" → 디젤). 선호 연료가 아니라는 이유로 다른 연료를 피하지 않는다.
- 오래 탈 차이거나 가족용이면 accident와 history를 올린다.
- reference_budget: 가격 점수의 기준. 재무 판단 예산(budget.agent.budget)이 있으면 보통 그것, 없으면 희망 가격(budget.user). 둘 다 없으면 null(가격 점수 없이 시세 대비로 본다).
- limits: 사용자가 정한 숫자 기준(가격·연식·주행거리). 코드가 기준을 넘은 만큼 점수를 깎으니 가중치로 따로 반영하지 않아도 된다.
- per_model_max: 30대 안에서 한 모델이 차지할 최대 대수. 보통 6. 검색된 모델이 적으면 늘린다.
- score 도구로 결과 요약(모델·가격·연료 분포)을 보고, 한쪽으로 쏠렸거나 니즈와 맞지 않으면 기준을 고쳐 한 번 더 부를 수 있다.
- reason: 기준을 그렇게 정한 이유 1~2문장.
"""


def _clean(criteria, fuels):
    """기준 검증: 가중치는 0~1, 연료는 DB 표기만, 모델당 대수는 1~30."""
    c = criteria.model_dump() if hasattr(criteria, "model_dump") else dict(criteria)
    c["weights"] = {k: min(1.0, max(0.0, float(c["weights"].get(k, 0)))) for k in scoring.ITEMS}
    if not any(c["weights"].values()):
        c["weights"] = scoring.default_criteria()["weights"]
    c["prefer_fuels"] = [f for f in c["prefer_fuels"] if f in fuels]
    c["avoid_fuels"] = [f for f in c["avoid_fuels"] if f in fuels and f not in c["prefer_fuels"]]
    c["per_model_max"] = min(TOP_N, max(1, int(c["per_model_max"] or 6)))
    if c["reference_budget"] is not None and c["reference_budget"] <= 0:
        c["reference_budget"] = None
    return c


def run(rows, needs, budget, limits=None):
    """(기준, 이유). rows: 검색된 매물. limits: 숫자 기준(tools/limits.py)."""
    limits = limits or {}
    fuels = db.column_values()["fuel"]
    agent = budget.get("agent") or {}
    reference = agent.get("budget") or budget.get("user")
    data = {
        "needs": {"listing_level": [i["text"] for i in needs["listing_level"]], "model_level": [i["text"] for i in needs["model_level"]]},
        "budget": {"user": budget.get("user"), "agent": agent and {k: agent.get(k) for k in ("budget", "stance", "reason")},
                   "search": budget.get("search")},
        "listings_summary": scoring.summarize(rows),
        "default_criteria": scoring.default_criteria(reference),
        "fuels": fuels,
        "limits": limits,
    }

    def score(**criteria):
        return scoring.score(rows, _clean(criteria, fuels), needs["rejected"], limits)

    tools = [llm.tool("score", Criteria, "점수 기준 → 상위 30대 요약(모델별 대수, 가격·연식 분포, 연료)과 앞쪽 5대", score)]
    out = llm.parse("shortlist", INSTRUCTIONS, data, ShortlistOutput, tools=tools, max_rounds=2)
    return _clean(out.criteria, fuels), out.reason
