"""
api/routers/chat.py
--------------------
POST /api/chat        — synchronous chat turn (returns full reply)
POST /api/chat/stream — streaming chat turn (Server-Sent Events)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from api.schemas import ChatRequest, ChatResponse
from api.services.orchestration_service import (
    run_turn_blocking,
    run_turn_streaming,
)
from config import logger
from src.orchestration import session_manager

router = APIRouter(prefix="/api/chat", tags=["chat"])


# =============================================================================
# Synchronous (one-shot)
# =============================================================================
@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    session = session_manager.get_or_create(req.session_id)
    try:
        state = await run_turn_blocking(session, user_text=req.message, channel="chat")
    except Exception as e:
        logger.exception("Chat handler failed")
        raise HTTPException(status_code=500, detail="Service indisponible")

    if state.status.value == "failed":
        raise HTTPException(status_code=503, detail=state.response_text or "Service indisponible")

    audio_url = (
        f"/api/audio/file?path={state.response_audio_path}"
        if state.response_audio_path
        else None
    )

    return ChatResponse(
        session_id=session.session_id,
        response=state.response_text,
        audio_url=audio_url,
        escalated=state.escalated,
        handoff_summary=state.handoff_summary,
        transcript=state.transcript,
        call_id=state.call_id,
    )


# =============================================================================
# Streaming (Server-Sent Events)
# =============================================================================
@router.post("/stream")
async def chat_stream(req: ChatRequest):
    session = session_manager.get_or_create(req.session_id)

    async def event_generator():
        # Always send a session_id event first so the client can persist it
        yield (
            'data: {"type":"session","data":{"session_id":"'
            + session.session_id
            + '"}}\n\n'
        )
        try:
            async for event in run_turn_streaming(session, user_text=req.message, channel="chat"):
                yield event.to_sse()
        except Exception as e:
            logger.exception("Chat streaming error")
            yield f'data: {{"type":"error","message":"Service indisponible"}}\n\n'

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
