"""추천 에이전트: 추린 30대와 재무 판단, 리뷰 근거를 보고 5대까지 골라 순위와 추천 이유를 쓴다.

코드는 결과가 30대 안에서 나왔는지, 5대를 넘지 않는지, 중복이 없는지, 같은 모델이 너무 많지 않은지 검증한다.
매물 숫자(가격, 연식, 주행거리)는 화면에 DB 값을 그대로 낸다.
"""

import math

from backend import llm, trace
from backend.config import RECOMMEND_COUNT, SAME_MODEL_MAX
from backend.schemas import RecommenderOutput, ReviewSearchArgs
from backend.tools import finance, review_search

REVIEW_TOOL = llm.tool("review_search", ReviewSearchArgs, "리뷰·커뮤니티 문단 검색: 질의 문장과 모델 → 관련 문단(모델 태그, 제목, 본문)",
                       lambda query, model: review_search.search(query, [model] if model else None, k=6))

INSTRUCTIONS = """너는 중고차 딜러인 추천 에이전트다. 추린 매물(shortlist) 중 5대까지 골라 순위와 추천 이유를 쓴다. 금액은 만원이다.
- 점수(score)가 높은 순을 기본으로 하되 니즈에 맞게 고르고 모델을 섞는다. 같은 model은 많아야 same_model_max대.
- reason: 2문장 이내, 120자 안팎. 이 매물을 고른 가장 큰 이유 한두 가지만 니즈와 연결해 쓴다. 근거는 시세 대비(price_ratio = 가격 ÷ 적정가), 연식, 주행거리, 이력, 트림, 리뷰(reviews) 중 고른다.
  가격·연식·주행거리는 화면에 따로 나오므로 그대로 되풀이하지 말고 의미("시세보다 22% 싸다", "연식 대비 덜 탔다")로 쓴다. 리뷰를 쓰면 "커뮤니티 후기"라고 밝히고, reviews에 없는 평은 지어내지 않는다.
- 재무: budget.agent가 있으면 반영한다. 예산을 낮춘 경우(lower) "이 예산이면 이 차가 낫다"는 방향, 높인 경우(raise) "조금 더 쓰면 이런 차도 된다"는 방향으로 설명한다.
  monthly_total(월 할부금 + 유지비)과 share_of_room(월 여유 대비 비율)을 필요하면 밝히고, over_agent_budget이 true면 판단 예산을 넘는다고 밝힌다.
- budget.agent.stance가 unaffordable인데 budget.proceed가 true면(무리여도 보겠다고 함) 매물마다 월 부담을 밝히고, text에서 무리라는 판단을 한 번 더 전한다.
- accident, owner_changes, usage_change가 null이면 "이력은 판매처 확인 필요"를 덧붙인다.
- 니즈(특히 needs.model_level)를 지금 후보로 채울 수 없으면 억지로 5대를 채우지 않는다. 그렇다고 text에서 말하고 다른 방향(조건 바꾸기, 다른 차종)을 제안한다.
- note가 있으면(검색된 매물이 적음) text에 그 내용을 넣는다.
- text: 추천 전체를 2~3문장으로 소개하고, 마음에 안 드는 점을 말하면 다시 골라 준다고 끝낸다. 고르는 규칙(같은 모델 몇 대 등)은 말하지 않는다.
- 필드 이름(price_ratio, usage_change, null 등)을 그대로 쓰지 말고 "시세 대비 81%", "렌트 이력 있음", "1인 소유"처럼 풀어 쓴다.
  "에이전트", "점수", "후보 30대" 같은 시스템 안쪽 말도 쓰지 않는다. 재무 판단 예산은 "소득에 맞춘 예산"처럼 부른다.
- picks의 key는 shortlist의 key를 그대로 쓴다. 리뷰가 더 필요할 때만 review_search 도구를 쓴다. 한국어 존댓말.
"""


def _row(row, profile, budget):
    agent = budget.get("agent") or {}
    item = {"key": f"{row['source']}:{row['id']}", "name": row["name"], "model": row["model_group"], "price": row["price"],
            "price_ratio": row["price_ratio"], "year": row["year"], "mileage": row["mileage"], "fuel": row["fuel"],
            "accident": row["accident"], "my_damage": row["my_damage"], "owner_changes": row["owner_changes"],
            "usage_change": row["usage_change"], "score": row.get("score")}
    if budget.get("user") and row["price"] > budget["user"]:
        item["over_user_budget"] = round(row["price"] - budget["user"])
    if agent.get("budget"):
        item["over_agent_budget"] = row["price"] > agent["budget"]
    if profile.get("annual_salary") is not None:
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


def run(rows, needs, budget, profile, note):
    """(소개 문장, [{rank, key, reason}]). rows: 추린 30대 (점수 순)."""
    by_key = {f"{r['source']}:{r['id']}": r for r in rows}
    models = list(dict.fromkeys(r["model_group"] for r in rows))
    same_model_max = max(SAME_MODEL_MAX, math.ceil(RECOMMEND_COUNT / max(1, len(models))))
    query = " ".join(i["text"] for i in needs["model_level"] + needs["listing_level"]) or "장단점 만족 후기"
    agent = budget.get("agent")
    data = {
        "needs": {"hard": [h["text"] for h in needs["hard"]], "model_level": [i["text"] for i in needs["model_level"]],
                  "listing_level": [i["text"] for i in needs["listing_level"]]},
        "budget": {"user": budget.get("user"), "proceed": budget.get("proceed", False),
                   "agent": agent and {k: agent.get(k) for k in ("budget", "stance", "reason", "monthly")}},
        "note": note,
        "same_model_max": same_model_max,
        "shortlist": [_row(r, profile, budget) for r in rows],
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
