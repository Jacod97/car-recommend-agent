"""사용자 입력 한 건을 처리한다. 화면이 호출하는 진입점."""

import copy
import re

from backend import db, trace
from backend.agents import orchestrator
from backend.agents.search import review, sql_agent
from backend.pipelines import recommend

TITLE_LENGTH = 20
SAVED_FIELDS = ["title", "updated_at", "profile", "filters", "messages", "active_recommendations", "needs", "finance"]


def handle(session, request):
    """request: schemas.ChatRequest. AssistantMessage(dict)를 돌려준다. 실패하면 세션을 이 턴 전으로 되돌린다."""
    saved = {name: copy.deepcopy(getattr(session, name)) for name in SAVED_FIELDS}
    try:
        return _handle(session, request)
    except Exception:
        for name, value in saved.items():
            setattr(session, name, value)
        raise


def _handle(session, request):
    trace.log(f"턴 시작 (상담 {session.session_id[:8]})", request.model_dump(exclude_none=True, mode="json"))
    if request.filters is not None:  # 검색 조건을 바꾸면 현재 추천을 비운다
        session.filters = request.filters.model_dump(exclude_defaults=True)
        session.active_recommendations = []
    if request.profile is not None:
        session.profile = request.profile.model_dump()
    if request.message:
        session.add_message("user", request.message)

    recommendations, citations = session.active_recommendations, []
    # 설문을 보낸 턴은 묻지 않고 바로 추천한다
    kind = "recommend" if request.profile is not None else None
    if kind is None:
        session.progress("질문 파악 중")
        selected = request.selected_listing.model_dump() if request.selected_listing else None
        route = orchestrator.route(request.message, session.active_recommendations, selected)
        kind = route.kind
    else:
        trace.log("분류 생략: 설문을 보낸 턴이라 바로 추천")

    if kind in ("recommend", "feedback"):
        text, recommendations = recommend.run(session)
        session.active_recommendations = recommendations
        message_type = "recommendation"
    elif kind == "listing_question":
        listing = _target_listing(session, request, route.rank)
        if listing is None:
            text, message_type = "어떤 매물이 궁금하신지 추천 번호나 매물을 골라 알려 주세요.", "clarification"
        else:
            session.progress("매물 정보 확인 중")
            text, message_type = sql_agent.answer(request.message, listing), "answer"
    elif kind == "model_question":
        session.progress("후기 검색 중")
        text, citations = review.answer(route.model, route.topic, request.message)
        message_type = "answer"
    else:
        session.progress("답변 작성 중")
        text, message_type = orchestrator.reply(session.conversation()), "answer"

    if session.title == "새 상담":
        title = request.message or (session.needs or {}).get("summary") or "추천 상담"
        session.title = title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH] + "…"
    message = session.add_message("assistant", text, type=message_type,
                                  recommendations=recommendations if message_type == "recommendation" else [],
                                  citations=citations)
    trace.log(f"답변 ({kind} → {message_type})", {
        "text": text,
        "recommendations": [{"rank": r["rank"], "key": f"{r['listing']['source']}:{r['listing']['id']}", "name": r["listing"]["name"],
                             "trim": r["listing"]["trim"], "price": r["listing"]["price"], "reason": r["reason"]}
                            for r in message["recommendations"]],
    })
    return message


def _target_listing(session, request, rank):
    if request.selected_listing:
        return db.get_listing(request.selected_listing.source, request.selected_listing.id)
    if rank is None and (match := re.search(r"(\d)\s*번", request.message or "")):
        rank = int(match.group(1))
    if rank and 1 <= rank <= len(session.active_recommendations):
        listing = session.active_recommendations[rank - 1]["listing"]
        return db.get_listing(listing["source"], listing["id"])
    return None
