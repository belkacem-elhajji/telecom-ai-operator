"""
api/routers/realtime.py
------------------------
OpenAI Realtime WebRTC session endpoint and project tool bridge.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.services.openai_realtime_service import (
    RealtimeConfigError,
    RealtimeUpstreamError,
    create_webrtc_answer,
    execute_realtime_tool,
)
from config import settings

_trial_used = 0
router = APIRouter(prefix="/api/realtime", tags=["realtime"])


class RealtimeConfigResponse(BaseModel):
    trial_seconds: int = 0
    trial_used: bool = False
    voice_provider: str
    realtime_enabled: bool
    has_api_key: bool
    model: str
    voice: str
    language: str
    reasoning_effort: str
    local_whisper_enabled: bool


class RealtimeOfferRequest(BaseModel):
    sdp: str = Field(..., min_length=1)


class RealtimeOfferResponse(BaseModel):
    sdp: str
    model: str
    voice: str


class RealtimeToolRequest(BaseModel):
    name: str = Field(..., min_length=1)
    arguments: Dict[str, Any] = Field(default_factory=dict)


class RealtimeToolResponse(BaseModel):
    name: str
    output: Dict[str, Any]


@router.get("/config", response_model=RealtimeConfigResponse)
async def realtime_config() -> RealtimeConfigResponse:
    return RealtimeConfigResponse(
        trial_seconds=45 if settings.live_trial and not settings.offline_demo else 0,
        trial_used=settings.live_trial and _trial_used >= 1,
        voice_provider="local_whisper" if settings.offline_demo else settings.voice_provider,
        realtime_enabled=settings.is_openai_realtime_voice,
        has_api_key=not settings.offline_demo and bool(settings.openai_api_key.strip()),
        model=settings.openai_realtime_model,
        voice=settings.openai_realtime_voice,
        language=settings.openai_realtime_language,
        reasoning_effort=settings.openai_realtime_reasoning_effort,
        local_whisper_enabled=settings.is_local_whisper_voice,
    )


@router.post("/webrtc/offer", response_model=RealtimeOfferResponse)
async def create_realtime_webrtc_session(payload: RealtimeOfferRequest) -> RealtimeOfferResponse:
    if not settings.is_openai_realtime_voice:
        raise HTTPException(
            status_code=409,
            detail="Realtime voice is disabled. Set VOICE_PROVIDER=openai_realtime and USE_LOCAL_WHISPER=false.",
        )

    global _trial_used
    if settings.live_trial:
        # Reserve before awaiting the provider, including failures and page reloads.
        if _trial_used >= 1:
            raise HTTPException(status_code=429, detail="Essai vocal déjà utilisé.")
        _trial_used += 1
    try:
        answer_sdp = await create_webrtc_answer(payload.sdp)
    except RealtimeConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RealtimeUpstreamError as exc:
        status = exc.status_code if 400 <= exc.status_code < 600 else 502
        raise HTTPException(status_code=status, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return RealtimeOfferResponse(
        sdp=answer_sdp,
        model=settings.openai_realtime_model,
        voice=settings.openai_realtime_voice,
    )


@router.post("/tool", response_model=RealtimeToolResponse)
async def realtime_tool(payload: RealtimeToolRequest) -> RealtimeToolResponse:
    try:
        output = await execute_realtime_tool(payload.name, payload.arguments)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return RealtimeToolResponse(name=payload.name, output=output)
