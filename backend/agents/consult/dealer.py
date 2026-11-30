"""딜러: 상위 30대에서 5대를 골라 추천 이유를 설명한다."""

import math
import re
from collections import Counter

from backend import llm
from backend.config import RECOMMEND_COUNT, SAME_MODEL_MAX
from backend.schemas import DealerOutput
from backend.tools.finance import monthly_payment, over_cap

INSTRUCTIONS = """너는 중고차 딜러 에이전트다. 점수 상위 매물(listings) 중 5대(5대보다 적으면 전부)를 골라 추천 이유를 쓴다. 금액은 만원이다.
- listings는 필수 조건(needs.required)을 모두 지킨 매물이다.
- 점수(score)가 높은 순을 기본으로 하되 모델을 섞는다. 같은 model은 많아야 same_model_max대.
- reason: 그 매물을 고른 이유를 1~2문장으로. 니즈(needs)와 연결하고, 시세 대비(price_ratio: 가격 ÷ 적정가), 연식, 주행거리, 이력, 트림을 근거로 쓴다.
- over_target은 희망 가격(needs.price_target)을 넘는 금액이다. 0보다 크면 "희망 가격보다 N만원 높지만"은 코드가 앞에 붙이니 쓰지 말고,
  희망 가격 이하 매물 대신 이 매물을 고른 이유를 수치로 비교해 쓴다(예: 연식이 2년 최신, 주행거리 4만km 짧음, 시세 대비 85%, 완전무사고).
  다른 매물과 같은 식의 이유를 쓰지 않는다. over_target이 0이면 희망 가격을 넘었다는 말을 하지 않는다.
- over_cap이 true면 "소득 대비 무리"를 이유에 밝힌다. monthly_payment는 현금을 빼고 할부할 때 월 할부금이다.
- accident, owner_changes, usage_change가 null이면 "이력 확인 필요"를 덧붙인다.
- text: 추천 전체를 2~3문장으로 소개한다. 고른 대수와 필수 조건을 맞춰 말하고, 마음에 안 드는 점을 말하면 다시 골라 준다고 끝낸다.
  모델을 몇 대까지 섞었는지 같은 고르는 규칙은 말하지 않는다.
- 필드 이름(price_ratio, usage_change, null 등)을 그대로 쓰지 말고 "시세 대비 81%", "렌트 이력 있음", "1인 소유"처럼 풀어 쓴다.
- picks의 key는 listings의 key를 그대로 쓴다. 한국어 존댓말.
"""


PRICE_PHRASE = r"^(?:(?!다\.)[^,]){0,40}?보다[^,]{0,20}?(높지만|비싸지만|초과하지만)[,\s]*"  # LLM이 앞에 쓴 "~보다 N만원 높지만"


def over_target(price, needs):
    target = needs.get("price_target")
    return round(price - target) if target and price > target else 0


def recommend(needs, finance, profile, rows):
    """(소개 문장, [(매물 행, 이유)])."""
    by_key = {f"{r['source']}:{r['id']}": r for r in rows}
    listings = [
        {"key": k, "name": r["name"], "model": r["model_group"], "price": r["price"], "fair_price": r["fair_price"],
         "price_ratio": r["price_ratio"], "year": r["year"], "mileage": r["mileage"], "fuel": r["fuel"],
         "accident": r["accident"], "my_damage": r["my_damage"], "owner_changes": r["owner_changes"],
         "usage_change": r["usage_change"], "score": r["score"], "over_target": over_target(r["price"], needs), "over_cap": over_cap(r["price"], finance),
         "monthly_payment": round(monthly_payment(r["price"], profile.get("cash"))) if finance else None}
        for k, r in by_key.items()
    ]
    # 모델이 적으면(사용자가 모델을 정한 경우 등) 같은 모델을 더 넣어 5대를 채운다
    same_model_max = max(SAME_MODEL_MAX, math.ceil(RECOMMEND_COUNT / len({r["model_group"] for r in rows})))
    data = {"needs": {k: needs[k] for k in ["summary", "required", "model_level", "price_target", "weights"]}, "finance": finance,
            "same_model_max": same_model_max, "listings": listings}
    out = llm.parse("dealer", INSTRUCTIONS, data, DealerOutput)

    # LLM이 고른 것을 규칙(같은 모델 2대, 5대)에 맞춰 거르고, 모자라면 점수순으로 채운다
    picks, per_model = [], Counter()

    def add(row, reason):
        if row in [p[0] for p in picks] or per_model[row["model_group"]] >= same_model_max or len(picks) >= RECOMMEND_COUNT:
            return
        if over := over_target(row["price"], needs):  # 넘은 금액은 코드가 붙인다 (LLM이 쓴 금액 문구는 지운다)
            reason = f"희망 가격보다 {over:,}만원 높지만, {re.sub(PRICE_PHRASE, '', reason)}"
        picks.append((row, reason))
        per_model[row["model_group"]] += 1

    for pick in out.picks:
        if pick.key in by_key:
            add(by_key[pick.key], pick.reason)
    for row in rows:
        add(row, f"니즈 점수 상위 매물이에요. 시세 대비 {row['price_ratio']:.0%} 가격입니다.")
    return out.text, picks
