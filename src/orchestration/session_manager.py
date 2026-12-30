"""
src/orchestration/session_manager.py
-------------------------------------
In-memory session manager.

A "session" represents a continuous conversation (potentially many turns)
with a single customer. It keeps the customer profile sticky so the
2nd turn doesn't need re-identification, and stores message history.

For a production deployment this would be Redis-backed. Here we keep
it simple and in-process.
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from src.schemas import CustomerProfile


@dataclass
class Message:
    role: str                    # "user" | "assistant"
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class Session:
    session_id: str
    customer: CustomerProfile = field(default_factory=CustomerProfile)
    messages: List[Message] = field(default_factory=list)
    call_ids: List[str] = field(default_factory=list)
    status: str = "new"
    pending_intent: Optional[str] = None
    pending_entities: dict = field(default_factory=dict)
    retries: int = 0
    escalated: bool = False
    handoff_summary: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_active: datetime = field(default_factory=datetime.utcnow)

    def add_message(self, role: str, content: str, **metadata) -> Message:
        msg = Message(role=role, content=content, metadata=metadata)
        self.messages.append(msg)
        self.last_active = datetime.utcnow()
        return msg

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "customer": self.customer.model_dump(exclude_none=True),
            "messages": [m.to_dict() for m in self.messages],
            "call_ids": self.call_ids,
            "status": self.status,
            "pending_intent": self.pending_intent,
            "pending_entities": self.pending_entities,
            "retries": self.retries,
            "escalated": self.escalated,
            "handoff_summary": self.handoff_summary,
            "created_at": self.created_at.isoformat(),
            "last_active": self.last_active.isoformat(),
        }


class SessionManager:
    """Thread-safe in-memory session store."""

    def __init__(self) -> None:
        self._sessions: Dict[str, Session] = {}
        self._lock = threading.RLock()

    def create(self) -> Session:
        sid = str(uuid.uuid4())
        with self._lock:
            session = Session(session_id=sid)
            self._sessions[sid] = session
        return session

    def get(self, session_id: str) -> Optional[Session]:
        with self._lock:
            return self._sessions.get(session_id)

    def get_or_create(self, session_id: Optional[str]) -> Session:
        if session_id:
            session = self.get(session_id)
            if session is not None:
                return session
        return self.create()

    def get_by_call_id(self, call_id: str) -> Optional[Session]:
        with self._lock:
            for session in self._sessions.values():
                if call_id in session.call_ids:
                    return session
        return None

    def list_sessions(self, limit: int = 50) -> List[Session]:
        with self._lock:
            return sorted(
                self._sessions.values(),
                key=lambda s: s.last_active,
                reverse=True,
            )[:limit]

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None


# Process-wide singleton
session_manager = SessionManager()
