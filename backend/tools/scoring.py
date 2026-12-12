"""점수 도구: 선별 에이전트가 정한 기준으로 매물을 줄 세워 상위 30대를 남긴다. LLM 없이 계산해 같은 입력이면 같은 결과가 나온다."""

import math
import statistics
from collections import Counter

from backend.config import DEFAULT_WEIGHTS, TOP_N
from backend.tools import limits as soft_limits

ACCIDENT_SCORES = {"완전무사고": 1.0, "단순교환무사고": 0.7, "사고": 0.1}
UNKNOWN = 0.5  # 정보가 빈 항목은 중간값
ITEMS = list(DEFAULT_WEIGHTS)


def clamp(x):
    return max(0.0, min(1.0, x))


def price_score(price, reference):
    """기준 예산 이하는 쌀수록 높고(0.5~1), 넘으면 넘은 만큼 크게 깎는다(1.2배에서 0)."""
    if not reference or not price:
        return UNKNOWN
    ratio = price / reference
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


def components(row, criteria, years):
    low, high = years
    prefer, avoid = set(criteria["prefer_fuels"]), set(criteria["avoid_fuels"])
    return {
        "price": price_score(row["price"], criteria["reference_budget"]),
        "value": clamp((1.3 - row["price_ratio"]) / 0.6) if row["price_ratio"] else UNKNOWN,  # 시세의 70%면 1, 130%면 0
        "year": (row["year"] - low) / (high - low) if high > low else UNKNOWN,
        "mileage": 1 - clamp(row["mileage"] / 200_000) if row["mileage"] is not None else UNKNOWN,
        "accident": ACCIDENT_SCORES.get(row["accident"], UNKNOWN),
        "history": history_score(row),
        "fuel": 1.0 if row["fuel"] in prefer else 0.0 if row["fuel"] in avoid else UNKNOWN,
    }


def default_criteria(reference_budget=None):
    return {"weights": dict(DEFAULT_WEIGHTS), "prefer_fuels": [], "avoid_fuels": [],
            "reference_budget": reference_budget, "per_model_max": 6}


def rank(rows, criteria, rejected=(), limits=None):
    """점수 상위 TOP_N대. 모델마다 per_model_max대까지 (모델이 적으면 TOP_N대를 채울 만큼 늘린다).
    limits: 숫자 기준(tools/limits.py). 기준을 넘은 매물은 넘은 만큼 점수를 깎는다."""
    rejected = set(rejected)
    rows = [dict(r) for r in rows if f"{r['source']}:{r['id']}" not in rejected]
    if not rows:
        return []
    weights = {k: max(0.0, float(criteria["weights"].get(k, 0))) for k in ITEMS}
    if not criteria["reference_budget"]:
        weights["price"] = 0.0  # 기준 예산이 없으면 가격 점수를 매길 수 없다. 시세 대비로만 본다
    total = sum(weights.values()) or 1
    years = (min(r["year"] for r in rows), max(r["year"] for r in rows))
    for r in rows:
        r["scores"] = {k: round(v, 3) for k, v in components(r, criteria, years).items()}
        score = sum(weights[k] * v for k, v in r["scores"].items()) / total
        r["score"] = round(max(0.0, score - soft_limits.penalty(r, limits or {})), 4)
    rows.sort(key=lambda r: (-r["score"], r["source"], r["id"]))

    model_max = max(int(criteria["per_model_max"]), math.ceil(TOP_N / len({r["model_group"] for r in rows})))
    picked, per_model = [], Counter()
    for r in rows:
        if per_model[r["model_group"]] < model_max:
            picked.append(r)
            per_model[r["model_group"]] += 1
        if len(picked) == TOP_N:
            break
    return picked


def summarize(rows):
    """매물 목록 요약: 대수, 모델별 대수, 가격·연식·주행거리 분포, 연료, 정보가 빈 매물 수."""
    if not rows:
        return {"count": 0}
    prices = sorted(r["price"] for r in rows if r["price"])
    quart = statistics.quantiles(prices, n=4) if len(prices) >= 4 else prices
    return {
        "count": len(rows),
        "models": dict(Counter(r["model_group"] for r in rows).most_common(15)),
        "price": {"min": prices[0], "quartiles": [round(q) for q in quart], "max": prices[-1]},
        "year": [min(r["year"] for r in rows), max(r["year"] for r in rows)],
        "mileage_median": statistics.median(r["mileage"] for r in rows if r["mileage"] is not None),
        "fuels": dict(Counter(r["fuel"] for r in rows).most_common()),
        "accident_unknown": sum(r["accident"] is None for r in rows),
        "history_unknown": sum(r["owner_changes"] is None for r in rows),
    }


def score(rows, criteria, rejected=(), limits=None):
    """점수 도구의 결과: 상위 30대 요약과 앞쪽 5대."""
    top = rank(rows, criteria, rejected, limits)
    return {"summary": summarize(top), "top5": [
        {"name": r["name"], "price": r["price"], "year": r["year"], "mileage": r["mileage"], "fuel": r["fuel"],
         "score": r["score"]} for r in top[:5]]}
