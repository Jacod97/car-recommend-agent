"""딜러: 상위 30대에서 5대를 골라 추천 이유를 설명한다."""

from collections import Counter

from backend import llm
from backend.config import RECOMMEND_COUNT, SAME_MODEL_MAX
from backend.schemas import DealerOutput
from backend.tools.finance import monthly_payment, over_cap

INSTRUCTIONS = """너는 중고차 딜러 에이전트다. 점수 상위 매물(listings) 중 5대를 골라 추천 이유를 쓴다. 금액은 만원이다.
- 점수(score)가 높은 순을 기본으로 하되 모델을 섞는다. 같은 model은 많아야 2대.
- reason: 그 매물을 고른 이유를 1~2문장으로. 니즈(needs)와 연결하고, 시세 대비(price_ratio: 가격 ÷ 적정가), 연식, 주행거리, 이력을 근거로 쓴다.
- 희망 가격(needs.price_target)을 넘는 매물은 넘는데도 고른 이유를 쓴다.
- over_cap이 true면 "소득 대비 무리"를 이유에 밝힌다. monthly_payment는 현금을 빼고 할부할 때 월 할부금이다.
- accident, owner_changes, usage_change가 null이면 "이력 확인 필요"를 덧붙인다.
- text: 추천 전체를 2~3문장으로 소개한다. 마음에 안 드는 점을 말하면 다시 골라 준다고 끝낸다.
- 필드 이름(price_ratio, usage_change, null 등)을 그대로 쓰지 말고 "시세 대비 81%", "렌트 이력 있음", "1인 소유"처럼 풀어 쓴다.
- picks의 key는 listings의 key를 그대로 쓴다. 한국어 존댓말.
"""


def recommend(needs, finance, profile, rows):
    """(소개 문장, [(매물 행, 이유)])."""
    by_key = {f"{r['source']}:{r['id']}": r for r in rows}
    listings = [
        {"key": k, "name": r["name"], "model": r["model_group"], "price": r["price"], "fair_price": r["fair_price"],
         "price_ratio": r["price_ratio"], "year": r["year"], "mileage": r["mileage"], "fuel": r["fuel"],
         "accident": r["accident"], "my_damage": r["my_damage"], "owner_changes": r["owner_changes"],
         "usage_change": r["usage_change"], "score": r["score"], "over_cap": over_cap(r["price"], finance),
         "monthly_payment": round(monthly_payment(r["price"], profile.get("cash"))) if finance else None}
        for k, r in by_key.items()
    ]
    data = {"needs": {k: needs[k] for k in ["summary", "model_level", "price_target", "weights"]}, "finance": finance, "listings": listings}
    out = llm.parse("dealer", INSTRUCTIONS, data, DealerOutput)

    # LLM이 고른 것을 규칙(같은 모델 2대, 5대)에 맞춰 거르고, 모자라면 점수순으로 채운다
    picks, per_model = [], Counter()

    def add(row, reason):
        if row in [p[0] for p in picks] or per_model[row["model_group"]] >= SAME_MODEL_MAX or len(picks) >= RECOMMEND_COUNT:
            return
        picks.append((row, reason))
        per_model[row["model_group"]] += 1

    for pick in out.picks:
        if pick.key in by_key:
            add(by_key[pick.key], pick.reason)
    for row in rows:
        add(row, f"니즈 점수 상위 매물이에요. 시세 대비 {row['price_ratio']:.0%} 가격입니다.")
    return out.text, picks
