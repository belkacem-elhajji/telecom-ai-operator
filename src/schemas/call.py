"""
src/schemas/call.py
--------------------
Pydantic models describing the state of a call as it flows through the agents.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class CallStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_USER = "waiting_for_user"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    FAILED = "failed"


class AgentEvent(BaseModel):
    """One observable event in the agent timeline (for the UI)."""

    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent: str
    message: str
    data: dict = Field(default_factory=dict)


class CustomerProfile(BaseModel):
    customer_id: Optional[int] = None
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None


class CallState(BaseModel):
    """Single source of truth carried through the LangGraph state machine."""

    call_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: CallStatus = CallStatus.NEW
    channel: str = "chat"

    # Voice
    audio_path: Optional[str] = None
    transcript: str = ""
    provider_failed: bool = False
    exact_reply: bool = False
    response_text: str = ""
    response_audio_path: Optional[str] = None

    # NLU
    intent: Optional[str] = None
    intent_confidence: float = 0.0
    entities: dict = Field(default_factory=dict)
    pending_intent: Optional[str] = None
    pending_entities: dict = Field(default_factory=dict)

    # Customer
    customer: CustomerProfile = Field(default_factory=CustomerProfile)

    # Tool execution
    tool_calls: List[dict] = Field(default_factory=list)
    tool_results: List[dict] = Field(default_factory=list)
    retries: int = 0

    # Full interaction history for final artifacts
    conversation_history: List[dict] = Field(default_factory=list)

    # Escalation
    escalated: bool = False
    escalation_reason: Optional[str] = None
    handoff_summary: Optional[str] = None

    # Final outcome
    outcome: str = "unknown"

    # Observable timeline (for UI)
    events: List[AgentEvent] = Field(default_factory=list)

    # ---------- Helpers ----------
    def log(self, agent: str, message: str, **data) -> None:
        self.events.append(AgentEvent(agent=agent, message=message, data=data))
