"""
api/routers/calls.py
--------------------
Unified turn endpoint for local multi-agent call processing.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.services.orchestration_service import finalize_call, process_user_turn
from config import logger

router = APIRouter(prefix="/api/calls", tags=["calls"])


class TurnRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    channel: str = "chat"
    session_id: Optional[str] = None


class TurnResponse(BaseModel):
    exact_reply: bool = False
    reply_audio: str | None = None
    success: bool
    session_id: str
    call_id: str
    status: str
    response: str
    transcript: str
    intent: Optional[str] = None
    entities: Dict[str, Any] = Field(default_factory=dict)
    tool_calls: list[dict] = Field(default_factory=list)
    tool_results: list[dict] = Field(default_factory=list)
    agent_events: list[dict] = Field(default_factory=list)
    escalated: bool = False
    escalation_reason: Optional[str] = None
    handoff_summary: Optional[str] = None
    outcome: str = "unknown"
    error: Optional[str] = None


class EndCallRequest(BaseModel):
    session_id: Optional[str] = None


@router.post("/{call_id}/turn", response_model=TurnResponse)
async def call_turn(call_id: str, payload: TurnRequest) -> TurnResponse:
    try:
        result = await process_user_turn(
            session_id=payload.session_id,
            call_id=None if call_id in {"new", "null", "undefined"} else call_id,
            user_text=payload.text,
            channel=payload.channel,
        )
    except Exception as exc:
        logger.exception("Unified call turn endpoint failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return TurnResponse(**result)


@router.post("/turn", response_model=TurnResponse)
async def session_turn(payload: TurnRequest) -> TurnResponse:
    try:
        result = await process_user_turn(
            session_id=payload.session_id,
            user_text=payload.text,
            channel=payload.channel,
        )
    except Exception as exc:
        logger.exception("Unified session turn endpoint failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return TurnResponse(**result)


@router.post("/{call_id}/end", response_model=TurnResponse)
async def end_call(call_id: str, payload: EndCallRequest) -> TurnResponse:
    try:
        result = await finalize_call(call_id=call_id, session_id=payload.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Call finalization failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return TurnResponse(**result)
