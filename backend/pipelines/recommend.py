"""추천: 니즈 분석부터 TOP5까지 실행한다.

설문·대화 → 니즈 분석(+재무) → 모델 선정 → SQL 에이전트 → 점수 계산 → 딜러 → TOP5
"""

from backend import db, trace
from backend.agents.consult import dealer, needs_analysis
from backend.agents.search import model_selection, sql_agent
from backend.config import PRICE_SEARCH_RATIO
from backend.tools import finance as finance_tool
from backend.tools import scoring


def run(session):
    """(답변 문장, Recommendation 목록). 세션의 니즈·재무 결과를 갱신한다."""
    profile = session.profile
    finance = finance_tool.calculate(profile)
    session.progress("취향 분석 중")
    needs = needs_analysis.analyze(profile, session.conversation(), session.active_recommendations, finance, session.filters)

    # 가격 목표: 니즈 분석 값 → 설문 → 재무 상한. 없으면 가격 조건 없이 시세 대비 싼 매물 위주
    target = needs["price_target"] or profile.get("price") or (finance and finance["price_cap"]) or None
    needs["price_target"] = target
    if target is None:
        needs["weights"]["price"] = 0
    previous = session.needs["rejected"] if session.needs else []
    needs["rejected"] = sorted(set(needs["rejected"]) | set(previous))
    session.needs, session.finance = needs, finance

    price_limit = round(target * PRICE_SEARCH_RATIO) if target else None
    trace.log("가격 범위", {"price_target": target, "price_limit": price_limit, "finance": finance, "rejected": needs["rejected"]})
    session.progress("후보 모델 선정 중")
    models = model_selection.select_models(needs, price_limit, session.filters)
    trace.log("후보 모델 (catalog에 있는 이름만)", {"models": models})
    session.progress("매물 검색 중")
    rows = sql_agent.find_listings(session, needs, models, price_limit)
    session.progress("점수 계산 중")
    top = scoring.rank(rows, needs)
    if not top and models:  # 후보 모델에 맞는 매물이 없으면 모델 제한 없이 다시 찾는다
        trace.log("후보 모델 매물 없음: 모델 제한 없이 다시 조회")
        top = scoring.rank(sql_agent.find_listings(session, needs, [], price_limit), needs)
    trace.log("점수 상위", {"weights": needs["weights"], "top": [
        {"key": db.key(r), "name": r["name"], "trim": r["trim"], "price": r["price"], "year": r["year"],
         "mileage": r["mileage"], "score": r["score"], "scores": r["scores"]} for r in top]})
    if not top:
        conditions = f"{', '.join(needs['required'])} 조건으로 " if needs["required"] else ""
        limit = f"{price_limit:,}만원 이하 " if price_limit else ""
        return f"{conditions}{limit}매물을 찾지 못했어요. 어떤 조건을 넓혀 볼까요?", []

    session.progress("추천 이유 정리 중")
    text, picks = dealer.recommend(needs, finance, profile, top)
    recommendations = [{"rank": i + 1, "listing": db.to_listing(row), "reason": reason} for i, (row, reason) in enumerate(picks)]
    return text, recommendations
