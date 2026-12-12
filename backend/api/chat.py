"""POST /chat: 사용자 입력을 graph.py에 넘기고 답변을 돌려준다. 상담 목록·이력 조회도 여기서 한다.

POST /chat/stream은 같은 일을 하면서 진행 단계를 SSE로 먼저 보낸다 (event: progress → reply 또는 error).
"""

import json
import queue
import threading
import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import StreamingResponse

from backend import db, graph, session as sessions
from backend.api import ApiError, to_api_error
from backend.schemas import ChatRequest

router = APIRouter(prefix="/chat")
COOKIE = "chat_owner"


def _no_store(response):
    response.headers["Cache-Control"] = "no-store"


def _session_or_404(session_id, owner):
    session = sessions.get(session_id, owner) if owner else None
    if session is None:
        raise ApiError(404, "SESSION_NOT_FOUND", "상담을 찾을 수 없습니다.")
    return session


def _start(body, request):
    """요청을 검사하고 세션을 잡는다(lock). (owner, session, is_new)"""
    owner = request.cookies.get(COOKIE)
    # 기존 상담은 조건(filters)만 보내도 된다: 화면에서 조건을 바꾸고 바로 다시 추천받을 때
    if not body.message and body.profile is None and (body.filters is None or body.session_id is None):
        raise ApiError(422, "VALIDATION_ERROR", "요청 값을 확인해 주세요.",
                       [{"field": "message", "message": "message 또는 profile이 필요합니다. 기존 상담은 filters만 보내도 됩니다."}])
    if body.selected_listing and db.get_listing(body.selected_listing.source, body.selected_listing.id) is None:
        raise ApiError(404, "LISTING_NOT_FOUND", "매물을 찾을 수 없습니다.")

    is_new = body.session_id is None
    if is_new:
        owner = owner or str(uuid.uuid4())
        session = sessions.create(owner)
    else:
        session = _session_or_404(body.session_id, owner)
    if not session.lock.acquire(blocking=False):
        raise ApiError(409, "TURN_IN_PROGRESS", "이전 메시지를 처리하고 있습니다.")
    return owner, session, is_new


def _run(session, body, is_new, listener=None):
    """턴을 처리하고 lock을 푼다. 새 세션이 실패하면 지운다."""
    session.listener = listener
    try:
        reply = graph.handle(session, body)
    except Exception:
        if is_new:
            sessions.SESSIONS.pop(session.session_id, None)
        raise
    finally:
        session.listener = None
        session.lock.release()
    return {"session": session.summary(), "filters": session.filters, "reply": reply}


def _set_cookie(request, response, owner):
    if request.cookies.get(COOKIE) != owner:
        response.set_cookie(COOKIE, owner, path="/chat", httponly=True, samesite="lax", secure=request.url.scheme == "https")


@router.post("")
def post_chat(body: ChatRequest, request: Request, response: Response):
    _no_store(response)
    owner, session, is_new = _start(body, request)
    result = _run(session, body, is_new)
    _set_cookie(request, response, owner)
    return result


@router.post("/stream")
def post_chat_stream(body: ChatRequest, request: Request):
    owner, session, is_new = _start(body, request)  # 검사 오류는 스트림 전에 일반 오류 본문으로 보낸다
    events = queue.Queue()

    def work():
        try:
            result = _run(session, body, is_new, lambda text: events.put(("progress", {"text": text})))
            events.put(("reply", result))
        except Exception as error:
            events.put(("error", to_api_error(error).body()))
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def stream():
        while (event := events.get()) is not None:
            name, data = event
            yield f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    response = StreamingResponse(stream(), media_type="text/event-stream")
    _no_store(response)
    _set_cookie(request, response, owner)
    return response


@router.get("/sessions")
def list_sessions(request: Request, response: Response,
                  limit: Annotated[int, Query(ge=1, le=100)] = 20, offset: Annotated[int, Query(ge=0)] = 0):
    _no_store(response)
    owner = request.cookies.get(COOKIE)
    items = sessions.list_for(owner) if owner else []
    return {"items": [s.summary() for s in items[offset:offset + limit]], "total": len(items), "limit": limit, "offset": offset}


@router.get("/sessions/{session_id}")
def get_session(session_id: uuid.UUID, request: Request, response: Response):
    _no_store(response)
    session = _session_or_404(session_id, request.cookies.get(COOKIE))
    return {
        "session": session.summary(),
        "filters": session.filters,
        "profile": {k: v for k, v in session.profile.items() if v not in (None, [])},
        "active_recommendations": session.active_recommendations,
        "messages": session.messages,
    }
