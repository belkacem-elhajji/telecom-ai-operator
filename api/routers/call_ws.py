"""
api/routers/call_ws.py
-----------------------
WebSocket /ws/call/{session_id}

Bidirectional protocol for the event-based voice call simulation mode.

Client → Server messages (JSON):
    { "type": "audio", "data": "<base64-encoded WAV/WebM>" }
    { "type": "text", "data": "..." }    # for typing during a call
    { "type": "ping" }
    { "type": "end_call" }

Server → Client messages (JSON):
    Every StreamEvent (.model_dump_json())
    Special end markers carry `type: "done"` or `type: "error"`.

The handler keeps the WebSocket open across multiple turns. Each audio message
is treated as one user turn, which keeps the demo stable and responsive without
pretending to be full-duplex telephony.
"""
from __future__ import annotations

import asyncio
import base64
import json
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.services.orchestration_service import run_turn_streaming
from config import logger
from src.orchestration import session_manager

router = APIRouter(tags=["call"])
MIN_AUDIO_BYTES = 4_000


# =============================================================================
# Helpers
# =============================================================================
async def _save_audio_b64(b64_data: str, ext: str = ".wav") -> Path:
    """Decode a base64 audio blob to a temp file."""
    if "," in b64_data:                       # strip data URL prefix if present
        b64_data = b64_data.split(",", 1)[1]
    if ext not in {".wav", ".webm", ".ogg", ".mp3", ".flac", ".m4a"} or len(b64_data) > 11184812:
        raise ValueError("Invalid audio")
    raw = base64.b64decode(b64_data, validate=True)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Audio exceeds 8 MiB")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    try:
        tmp.write(raw)
        tmp.flush()
        return Path(tmp.name)
    finally:
        tmp.close()


async def _send_json(ws: WebSocket, payload: dict) -> None:
    try:
        await ws.send_text(json.dumps(payload, ensure_ascii=False, default=str))
    except Exception:
        # Client likely disconnected; let the outer loop handle it
        pass


# =============================================================================
# WebSocket endpoint
# =============================================================================
@router.websocket("/ws/call/{session_id}")
async def call_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()

    # Create or reuse the session
    if session_id in ("new", "", "null", "undefined"):
        session = session_manager.create()
    else:
        session = session_manager.get_or_create(session_id)

    await _send_json(
        websocket,
        {"type": "session", "data": {"session_id": session.session_id}},
    )
    await _send_json(
        websocket,
        {
            "type": "agent_event",
            "agent": "Orchestrator",
            "message": "Call started",
            "data": {"session_id": session.session_id, "mode": "realtime"},
        },
    )
    await _send_json(
        websocket,
        {"type": "ready", "message": "Connected. Send audio or text to start."},
    )

    logger.info(f"🔌 WS opened for session {session.session_id}")

    try:
        while True:
            # Wait for a client message
            try:
                raw = await websocket.receive_text()
            except WebSocketDisconnect:
                break

            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _send_json(websocket, {"type": "error", "message": "Invalid JSON"})
                continue

            mtype = msg.get("type")

            if mtype == "ping":
                await _send_json(websocket, {"type": "pong"})
                continue

            if mtype == "end_call":
                await _send_json(
                    websocket,
                    {
                        "type": "agent_event",
                        "agent": "Orchestrator",
                        "message": "Call ended by user",
                        "data": {"session_id": session.session_id, "mode": "realtime"},
                    },
                )
                await _send_json(websocket, {"type": "call_ended"})
                break

            # ----- Process a turn -----
            audio_path: Optional[Path] = None
            user_text = ""

            if mtype == "audio":
                b64 = msg.get("data", "")
                ext = msg.get("format", ".wav")
                if not b64:
                    await _send_json(websocket, {"type": "error", "message": "Empty audio"})
                    continue
                try:
                    audio_path = await _save_audio_b64(b64, ext=ext)
                except Exception as e:
                    logger.exception("Audio decoding failed")
                    await _send_json(websocket, {"type": "error", "message": "Invalid audio"})
                    continue
                if audio_path.stat().st_size < MIN_AUDIO_BYTES:
                    audio_path.unlink(missing_ok=True)
                    logger.warning(
                        "Ignoring too-small audio blob from call client: "
                        f"{audio_path} size={audio_path.stat().st_size} bytes"
                    )
                    await _send_json(
                        websocket,
                        {
                            "type": "agent_event",
                            "agent": "voice_agent",
                            "message": "Audio too short or empty; listening again.",
                        },
                    )
                    await _send_json(websocket, {"type": "turn_end"})
                    continue

            elif mtype == "text":
                user_text = (msg.get("data") or "").strip()
                if not user_text:
                    await _send_json(websocket, {"type": "error", "message": "Empty text"})
                    continue
                logger.info("Received text turn")
            else:
                await _send_json(websocket, {"type": "error", "message": f"Unknown message type: {mtype}"})
                continue

            # Stream the orchestrator events back to the client
            try:
                async for event in run_turn_streaming(
                    session,
                    user_text=user_text,
                    audio_path=str(audio_path) if audio_path else None,
                    channel="call_ws",
                ):
                    await websocket.send_text(event.model_dump_json())
            except WebSocketDisconnect:
                break
            except Exception as e:
                logger.exception("Turn streaming failed")
                await _send_json(websocket, {"type": "error", "message": "Service indisponible"})

            finally:
                if audio_path:
                    audio_path.unlink(missing_ok=True)

            # Send a turn marker so the client can start recording again
            await _send_json(websocket, {"type": "turn_end"})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.exception("WebSocket loop crashed")
        try:
            await _send_json(websocket, {"type": "error", "message": "Service indisponible"})
        except Exception:
            pass
    finally:
        logger.info(f"🔌 WS closed for session {session.session_id}")
        try:
            await websocket.close()
        except Exception:
            pass
