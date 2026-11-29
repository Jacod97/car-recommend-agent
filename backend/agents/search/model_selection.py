"""모델 선정: 모델 수준 니즈에 맞는 후보 모델을 고른다."""

from backend import db, llm
from backend.schemas import Candidates

INSTRUCTIONS = """너는 중고차 추천 시스템의 모델 선정 에이전트다. 니즈(needs)를 보고 catalog에서 후보 모델을 3~6개 고른다.
- models에는 catalog의 model 이름을 그대로 쓴다.
- model_level 니즈(크기, 공간, 연비 등)에 맞는 모델을 고른다. 같은 돈으로 살 수 있으면 한 급 위 모델도 하나쯤 넣는다.
- catalog의 price_min이 price_limit보다 크면 그 가격에 살 매물이 없으니 고르지 않는다.
- 매물 수(n)가 너무 적은 모델(3대 미만)은 피한다.
- reason: 고른 이유를 한 문장으로.
"""


def select_models(needs, price_limit):
    """후보 모델 이름 목록. 고르지 못하면 빈 목록(모델 제한 없음)."""
    bodies = set(needs["required"]["body_types"])
    catalog = [
        {"model": m["model_group"], "brand": m["brand"], "body": m["body"], "n": m["n"],
         "price_min": m["price_min"], "price_avg": m["price_avg"], "years": f"{m['year_min']}~{m['year_max']}"}
        for m in db.model_catalog()
        if (not bodies or m["body"] in bodies) and (price_limit is None or m["price_min"] <= price_limit)
    ]
    if not catalog:
        return []
    data = {"needs": {k: needs[k] for k in ["model_level", "required", "price_target", "summary"]},
            "price_limit": price_limit, "catalog": catalog}
    names = {m["model"] for m in catalog}
    out = llm.parse("model_selection", INSTRUCTIONS, data, Candidates)
    return [m for m in dict.fromkeys(out.models) if m in names]
