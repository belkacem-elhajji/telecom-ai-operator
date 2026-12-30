"""
api/main.py
------------
FastAPI application entry point.

Run with:
    uvicorn api.main:app --reload --host 127.0.0.1 --port 8010
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Initialise logging first (before anything else logs)
from config import logger, setup_logging, settings  # noqa: E402

setup_logging()

from api.routers import audio, call_ws, calls, chat, handoffs, health, realtime, sessions  # noqa: E402
from src.db import healthcheck  # noqa: E402


# =============================================================================
# Lifecycle
# =============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 70)
    logger.info("🚀 Telecom AI Operator — FastAPI backend")
    if settings.fictional_data:
        from src.db.bootstrap import bootstrap
        bootstrap()
        logger.info("Offline demo | SQLite" if settings.offline_demo else "Live trial | fictional data | SQLite")
    else:
        logger.info("Connected mode | MySQL")
    logger.info(f"   Whisper: {settings.whisper_model}")
    logger.info("=" * 70)

    if not healthcheck():
        logger.warning("⚠️  MySQL is not reachable. Start XAMPP and check your .env.")

    # Warm up the orchestrator so the first request is fast
    try:
        from api.services.orchestration_service import get_orchestrator
        get_orchestrator()
        logger.info("✅ Orchestrator warmed up.")
    except Exception:
        logger.exception("Failed to warm up orchestrator")

    yield

    logger.info("👋 Shutting down.")


# =============================================================================
# App
# =============================================================================
app = FastAPI(
    title="Telecom AI Operator API",
    description="Agentic call center backend — chat, audio, and event-based voice call simulation endpoints.",
    version="1.0.0",
    lifespan=lifespan,
)

# Local single-user application. CORS alone does not reject cross-origin writes.
from api.local_access import LocalAccess
app.add_middleware(LocalAccess)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",        # Vite default
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Global error handler
# =============================================================================
@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    logger.exception(f"Unhandled error on {request.url.path}")
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": "Service indisponible"},
    )


# =============================================================================
# Routes
# =============================================================================
app.include_router(health.router)
app.include_router(calls.router)
app.include_router(chat.router)
app.include_router(audio.router)
app.include_router(sessions.router)
app.include_router(handoffs.router)
app.include_router(call_ws.router)
app.include_router(realtime.router)


@app.get("/")
async def root():
    return {
        "name": "Telecom AI Operator API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /api/health",
            "chat": "POST /api/chat",
            "chat_stream": "POST /api/chat/stream",
            "audio": "POST /api/audio",
            "audio_stream": "POST /api/audio/stream",
            "audio_file": "GET /api/audio/file?path=...",
            "sessions": "GET /api/sessions",
            "session_detail": "GET /api/sessions/{id}",
            "handoffs": "GET /api/handoffs",
            "call_websocket": "WS /ws/call/{session_id}",
            "realtime_config": "GET /api/realtime/config",
            "realtime_webrtc": "POST /api/realtime/webrtc/offer",
        },
    }
