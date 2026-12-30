"""
api/routers/health.py
----------------------
GET /api/health — system status (DB, Groq, TTS, Whisper).
"""
from __future__ import annotations

from fastapi import APIRouter

from api.schemas import HealthResponse
from config import settings
from src.db import healthcheck
from src.voice.edge_tts_synth import is_available as edge_tts_available
from src.voice.tts import _check_piper

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    database_ok = healthcheck()
    groq_ok = not settings.offline_demo and bool(settings.groq_api_key) and "replace_me" not in settings.groq_api_key.lower()
    # TTS is available if EITHER edge-tts OR Piper is usable
    tts_ok = (not settings.fictional_data and edge_tts_available()) or _check_piper()

    if database_ok and (settings.offline_demo or groq_ok):
        status = "ok"
    elif database_ok or groq_ok:
        status = "degraded"
    else:
        status = "down"

    return HealthResponse(
        status=status,
        offline_demo=settings.offline_demo,
        live_trial=settings.live_trial and not settings.offline_demo,
        database_ok=database_ok,
        mysql=database_ok and not settings.fictional_data,
        groq=groq_ok,
        tts=tts_ok,
        whisper_model=settings.whisper_model,
    )
