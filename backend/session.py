"""사용자별 대화 상태를 저장하고 불러온다. 지금은 메모리에 둔다 (서버를 다시 켜면 사라짐)."""

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Session:
    owner: str
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = "새 상담"
    updated_at: str = field(default_factory=now)
    profile: dict = field(default_factory=dict)       # 설문 (schemas.Profile)
    filters: dict = field(default_factory=dict)       # 화면 검색 필터 (schemas.Filters)
    messages: list = field(default_factory=list)      # UserMessage / AssistantMessage
    active_recommendations: list = field(default_factory=list)
    needs: dict | None = None                         # 마지막 니즈 (schemas.Needs)
    finance: dict | None = None                       # 마지막 재무 결과
    sql: dict = field(default_factory=dict)           # 필수 조건이 같으면 같은 SQL을 다시 쓰려고 저장 {필수 조건: WHERE 절}
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    listener: object = field(default=None, repr=False)  # 진행 단계를 받는 함수 (POST /chat/stream)

    def progress(self, text):
        """지금 하는 일을 화면에 알린다."""
        if self.listener:
            self.listener(text)

    def summary(self):
        return {"session_id": self.session_id, "title": self.title, "updated_at": self.updated_at}

    def add_message(self, role, text, **extra):
        message = {"message_id": str(uuid.uuid4()), "role": role, "text": text, "created_at": now(), **extra}
        self.messages.append(message)
        self.updated_at = message["created_at"]
        return message

    def conversation(self):
        """에이전트에 넘기는 대화: 역할과 본문만."""
        return [{"role": m["role"], "text": m["text"]} for m in self.messages]


SESSIONS: dict[str, Session] = {}


def create(owner):
    session = Session(owner=owner)
    SESSIONS[session.session_id] = session
    return session


def get(session_id, owner):
    session = SESSIONS.get(str(session_id))
    return session if session and session.owner == owner else None


def list_for(owner):
    sessions = [s for s in SESSIONS.values() if s.owner == owner]
    return sorted(sessions, key=lambda s: (s.updated_at, s.session_id), reverse=True)
