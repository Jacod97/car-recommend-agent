"""점수 계산: 매물 수준 니즈에 가까운 순으로 매물을 줄 세운다. LLM 없이 코드로 계산해서 같은 입력이면 같은 결과가 나온다."""

import math
from collections import Counter

from backend.config import PER_MODEL_TOP, TOP_N

ACCIDENT_SCORES = {"완전무사고": 1.0, "단순교환무사고": 0.7, "사고": 0.1}
UNKNOWN = 0.5  # 정보가 빈 항목은 중간값


def clamp(x):
    return max(0.0, min(1.0, x))


def price_score(price, target):
    """희망 가격 이하는 쌀수록 높고(0.5~1), 넘으면 넘은 만큼 크게 깎는다(1.2배에서 0)."""
    if target is None or not price:
        return UNKNOWN
    ratio = price / target
    return 1 - 0.5 * ratio if ratio <= 1 else max(0.0, 0.5 - 2.5 * (ratio - 1))


def history_score(row):
    if row["owner_changes"] is None and row["usage_change"] is None:
        return UNKNOWN
    score = 1.0
    if row["owner_changes"] is not None:
        score -= 0.15 * max(0, row["owner_changes"] - 1)
    if row["usage_change"]:
        score -= 0.4
    return clamp(score)


def components(row, needs, years):
    low, high = years
    return {
        "price": price_score(row["price"], needs["price_target"]),
        # 시세의 70%면 1, 130%면 0
        "value": clamp((1.3 - row["price_ratio"]) / 0.6) if row["price_ratio"] else UNKNOWN,
        "year": (row["year"] - low) / (high - low) if high > low else UNKNOWN,
        "mileage": 1 - clamp(row["mileage"] / 200_000) if row["mileage"] is not None else UNKNOWN,
        "accident": ACCIDENT_SCORES.get(row["accident"], UNKNOWN),
        "history": history_score(row),
        "fuel": 1.0 if row["fuel"] in needs["prefer_fuels"] else 0.0 if row["fuel"] in needs["avoid_fuels"] else UNKNOWN,
    }


def rank(rows, needs):
    """rows: SQL 결과(매물 dict 목록), needs: schemas.Needs(dict). 점수 상위 TOP_N대를 모델마다 PER_MODEL_TOP대까지 고른다.
    모델이 적으면(사용자가 모델을 정한 경우 등) 모델마다 더 많이 넘겨 TOP_N대를 채운다."""
    rejected = set(needs["rejected"])
    rows = [r for r in rows if f"{r['source']}:{r['id']}" not in rejected]
    if not rows:
        return []
    weights = needs["weights"]
    total_weight = sum(weights.values()) or 1
    years = (min(r["year"] for r in rows), max(r["year"] for r in rows))
    for r in rows:
        r["scores"] = {k: round(v, 3) for k, v in components(r, needs, years).items()}
        r["score"] = round(sum(weights[k] * v for k, v in r["scores"].items()) / total_weight, 4)
    rows.sort(key=lambda r: (-r["score"], r["source"], r["id"]))

    model_max = max(PER_MODEL_TOP, math.ceil(TOP_N / len({r["model_group"] for r in rows})))
    picked, per_model = [], Counter()
    for r in rows:
        if per_model[r["model_group"]] < model_max:
            picked.append(r)
            per_model[r["model_group"]] += 1
        if len(picked) == TOP_N:
            break
    return picked
