"""
api/schemas.py
---------------
Request/response models for the public API.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# =============================================================================
# Chat
# =============================================================================
class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    session_id: str
    response: str
    audio_url: Optional[str] = None
    escalated: bool = False
    handoff_summary: Optional[str] = None
    transcript: str = ""
    call_id: str


# =============================================================================
# Audio
# =============================================================================
class AudioResponse(BaseModel):
    session_id: str
    transcript: str
    response: str
    audio_url: Optional[str] = None
    escalated: bool = False
    handoff_summary: Optional[str] = None
    call_id: str


# =============================================================================
# Session / history
# =============================================================================
class MessageOut(BaseModel):
    role: str
    content: str
    timestamp: str
    metadata: dict = Field(default_factory=dict)


class CustomerOut(BaseModel):
    customer_id: Optional[int] = None
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None


class SessionOut(BaseModel):
    session_id: str
    customer: CustomerOut
    messages: List[MessageOut]
    call_ids: List[str]
    escalated: bool
    handoff_summary: Optional[str] = None
    created_at: str
    last_active: str


class SessionListItem(BaseModel):
    session_id: str
    customer_name: Optional[str] = None
    message_count: int
    escalated: bool
    last_active: str


# =============================================================================
# Health
# =============================================================================
class HealthResponse(BaseModel):
    status: str                     # "ok" | "degraded" | "down"
    live_trial: bool = False
    offline_demo: bool
    database_ok: bool
    mysql: bool
    groq: bool
    tts: bool
    whisper_model: str
    version: str = "1.0.0"


# =============================================================================
# Handoff queue
# =============================================================================
class HandoffItem(BaseModel):
    handoff_id: str
    call_id: str
    customer_id: Optional[int] = None
    reason: str
    summary: str
    transcript: str
    queued_at: str


class HandoffListResponse(BaseModel):
    queue: List[HandoffItem]
    total: int


# =============================================================================
# Errors
# =============================================================================
class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
