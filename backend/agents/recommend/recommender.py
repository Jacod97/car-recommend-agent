"""추천 에이전트: 추린 30대와 리뷰 근거를 보고 5대까지 골라 순위와 추천 이유를 쓴다.

예산과 그 계산 근거는 화면이 따로 안내하므로(tools/finance.explain) 추천 문장에는 쓰지 않게 한다.

코드는 결과가 30대 안에서 나왔는지, 5대를 넘지 않는지, 중복이 없는지, 같은 모델이 너무 많지 않은지 검증한다.
매물 숫자(가격, 연식, 주행거리)는 화면에 DB 값을 그대로 낸다.
"""

import math

from backend import llm, trace
from backend.config import RECOMMEND_COUNT, SAME_MODEL_MAX
from backend.schemas import RecommenderOutput, ReviewSearchArgs
from backend.tools import finance, review_search
from backend.tools import limits as soft_limits

REVIEW_TOOL = llm.tool("review_search", ReviewSearchArgs, "리뷰·커뮤니티 문단 검색: 질의 문장과 모델 → 관련 문단(모델 태그, 제목, 본문)",
                       lambda query, model: review_search.search(query, [model] if model else None, k=6))

INSTRUCTIONS = """너는 중고차 딜러인 추천 에이전트다. 추린 매물(shortlist) 중 5대까지 골라 순위와 추천 이유를 쓴다. 금액은 만원이다.
- 점수(score)가 높은 순을 기본으로 하되 니즈에 맞게 고르고 모델을 섞는다. 같은 model은 많아야 same_model_max대.
- reason: 2문장 이내, 120자 안팎. 이 매물을 고른 가장 큰 이유 한두 가지만 니즈와 연결해 쓴다. 근거는 시세 대비(price_ratio = 가격 ÷ 적정가), 연식, 주행거리, 이력, 트림, 리뷰(reviews) 중 고른다.
  가격·연식·주행거리는 화면에 따로 나오므로 그대로 되풀이하지 말고 의미("시세보다 22% 싸다", "연식 대비 덜 탔다")로 쓴다. 리뷰를 쓰면 "커뮤니티 후기"라고 밝히고, reviews에 없는 평은 지어내지 않는다.
- 예산: 예산과 그 계산 근거는 화면이 따로 안내한다. text와 reason에 예산, 소득, 월 부담, 예산 대비 가격 이야기를 쓰지 않는다.
  예외: budget.unaffordable_proceed가 true면(무리라는 판단을 듣고도 보겠다고 함) 매물마다 월 부담(monthly_total)을 밝히고, text에서 무리라는 판단을 한 번 더 전한다.
- exceeds: 그 매물이 사용자가 정한 기준(예산, 가격, 주행거리, 연식)을 조금 넘은 항목이다. 넘은 만큼보다 나은 점이 분명할 때만 고르고, reason에는 그 나은 점을 쓴다. 넘은 수치는 화면에 따로 표시되니 쓰지 않는다.
- accident, owner_changes, usage_change가 null이면 "이력은 판매처 확인 필요"를 덧붙인다.
- 니즈(특히 needs.model_level)를 지금 후보로 채울 수 없으면 억지로 5대를 채우지 않는다. 그렇다고 text에서 말하고 다른 방향(조건 바꾸기, 다른 차종)을 제안한다.
- note가 있으면(검색된 매물이 적음) text에 그 내용을 넣는다.
- text: 추천 전체를 2~3문장으로 소개하고, 마음에 안 드는 점을 말하면 다시 골라 준다고 끝낸다. 고르는 규칙(같은 모델 몇 대 등)은 말하지 않는다.
- 필드 이름(price_ratio, usage_change, null 등)을 그대로 쓰지 말고 "시세 대비 81%", "렌트 이력 있음", "1인 소유"처럼 풀어 쓴다.
  "에이전트", "점수", "후보 30대" 같은 시스템 안쪽 말도 쓰지 않는다.
- picks의 key는 shortlist의 key를 그대로 쓴다. 리뷰가 더 필요할 때만 review_search 도구를 쓴다. 한국어 존댓말.
"""


def unaffordable_proceed(budget):
    """무리라는 판단을 듣고도 매물을 보겠다고 한 상태. 이때만 추천 이유에 월 부담을 밝힌다."""
    return (budget.get("agent") or {}).get("stance") == "unaffordable" and budget.get("proceed", False)


def budget_reference(budget):
    """예산을 넘었는지 볼 기준: 재무 판단 예산, 없으면 희망 가격."""
    return (budget.get("agent") or {}).get("budget") or budget.get("user")


def exceeds(row, limits, budget):
    """사용자가 정한 기준을 넘은 항목 (화면 표시용, LLM 없이 계산). [{kind, limit, over}]
    kind: budget(예산), price·mileage·year(화면 필터나 대화의 숫자 기준). 가격 기준이 있으면 예산 대신 그것을 본다."""
    items = [{"kind": e["column"], "limit": e["limit"], "over": round(e["over"])} for e in soft_limits.excess(row, limits)]
    reference = budget_reference(budget)
    if reference and not any(name.startswith("price") for name in limits) and row["price"] and row["price"] > reference:
        items.insert(0, {"kind": "budget", "limit": reference, "over": round(row["price"] - reference)})
    return items


def _row(row, profile, budget, limits):
    item = {"key": f"{row['source']}:{row['id']}", "name": row["name"], "model": row["model_group"], "price": row["price"],
            "price_ratio": row["price_ratio"], "year": row["year"], "mileage": row["mileage"], "fuel": row["fuel"],
            "accident": row["accident"], "my_damage": row["my_damage"], "owner_changes": row["owner_changes"],
            "usage_change": row["usage_change"], "score": row.get("score")}
    over = [{"kind": e["kind"], "over": e["over"]} for e in exceeds(row, limits, budget)]
    if over:
        item["exceeds"] = over
    if unaffordable_proceed(budget) and profile.get("annual_salary") is not None:
        item.update(finance.burden(row["price"], profile))
    return item


def _validate(out, by_key, same_model_max):
    picks, per_model, problems = [], {}, []
    for pick in out.picks:
        row = by_key.get(pick.key)
        if row is None:
            problems.append(f"{pick.key}: 후보에 없는 매물")
        elif pick.key in [p["key"] for p in picks]:
            problems.append(f"{pick.key}: 중복")
        elif per_model.get(row["model_group"], 0) >= same_model_max:
            problems.append(f"{pick.key}: 같은 모델이 {same_model_max}대를 넘음")
        elif len(picks) < RECOMMEND_COUNT:
            picks.append({"key": pick.key, "reason": pick.reason})
            per_model[row["model_group"]] = per_model.get(row["model_group"], 0) + 1
    return picks, problems


def run(rows, needs, budget, profile, note, limits=None):
    """(소개 문장, [{rank, key, reason}]). rows: 추린 30대 (점수 순). limits: 숫자 기준(tools/limits.py)."""
    by_key = {f"{r['source']}:{r['id']}": r for r in rows}
    models = list(dict.fromkeys(r["model_group"] for r in rows))
    same_model_max = max(SAME_MODEL_MAX, math.ceil(RECOMMEND_COUNT / max(1, len(models))))
    query = " ".join(i["text"] for i in needs["model_level"] + needs["listing_level"]) or "장단점 만족 후기"
    # 예산 근거는 화면이 따로 안내한다. 무리라는 판단 뒤에 보는 경우만 그 판단을 넘긴다
    proceed = unaffordable_proceed(budget)
    data = {
        "needs": {"hard": [h["text"] for h in needs["hard"]], "model_level": [i["text"] for i in needs["model_level"]],
                  "listing_level": [i["text"] for i in needs["listing_level"]]},
        "budget": {"unaffordable_proceed": proceed, "reason": budget["agent"]["reason"] if proceed else None},
        "note": note,
        "same_model_max": same_model_max,
        "shortlist": [_row(r, profile, budget, limits or {}) for r in rows],
        "reviews": {m: [f"[{x['kind']}] {x['text'][:200]}" for x in review_search.search(query, [m], k=2)] for m in models[:8]},
    }
    out = llm.parse("recommender", INSTRUCTIONS, data, RecommenderOutput, tools=[REVIEW_TOOL], max_rounds=2)
    picks, problems = _validate(out, by_key, same_model_max)
    if problems:
        trace.log("recommender 검증", {"problems": problems, "kept": [p["key"] for p in picks]})
    if problems and rows:  # 하나라도 빠지면 소개 문장이 빠진 차를 말할 수 있어서 한 번 더 시킨다
        data["previous"] = {"problems": problems, "kept": [p["key"] for p in picks]}
        out = llm.parse("recommender", INSTRUCTIONS, data, RecommenderOutput, tools=[REVIEW_TOOL], max_rounds=1)
        picks, problems = _validate(out, by_key, same_model_max)
    return out.text, [{"rank": i + 1, **p} for i, p in enumerate(picks)]
