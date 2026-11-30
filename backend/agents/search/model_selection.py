"""모델 선정: 필수 조건과 모델 수준 니즈에 맞는 후보 모델을 고른다."""

from backend import db, llm
from backend.schemas import Candidates, Filters

INSTRUCTIONS = """너는 중고차 추천 시스템의 모델 선정 에이전트다. 니즈(needs)를 보고 catalog에서 후보 모델을 3~6개 고른다.
- models에는 catalog의 model 이름을 그대로 쓴다.
- 필수 조건(needs.required)을 먼저 지킨다. 모델이나 세대를 정했으면 그 모델만 고른다(1개여도 된다).
  차종, 제조사, 국산·수입 조건이 있으면 맞지 않는 모델은 고르지 않는다.
- 그다음 model_level 니즈(크기, 공간, 연비 등)에 맞는 모델을 고른다. 같은 돈으로 살 수 있으면 한 급 위 모델도 하나쯤 넣는다.
- catalog는 화면 필터와 가격 범위(price_limit 이하)로 이미 거른 목록이다. 매물 수(n)가 3대 미만인 모델은 피한다.
- reason: 고른 이유를 한 문장으로.
"""


def select_models(needs, price_limit, filters):
    """후보 모델 이름 목록. 모델을 좁힐 필요가 없거나 고르지 못하면 빈 목록(모델 제한 없음)."""
    screen = Filters(**filters)
    if screen.model:  # 화면에서 모델을 골랐으면 그 모델 안에서만 찾으므로 고르지 않는다
        return []
    catalog = [
        {"model": m["model_group"], "brand": m["brand"], "body": m["body"], "n": m["n"],
         "price_min": m["price_min"], "price_avg": m["price_avg"], "years": f"{m['year_min']}~{m['year_max']}"}
        for m in db.model_catalog(screen, price_limit)
    ]
    if len(catalog) <= 1:
        return []
    data = {"needs": {k: needs[k] for k in ["required", "model_level", "price_target", "summary"]},
            "price_limit": price_limit, "catalog": catalog}
    names = {m["model"] for m in catalog}
    out = llm.parse("model_selection", INSTRUCTIONS, data, Candidates)
    return [m for m in dict.fromkeys(out.models) if m in names]
