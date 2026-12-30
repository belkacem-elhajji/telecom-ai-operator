"""
api/services/orchestration_service.py
-------------------------------------
Async bridge around the synchronous local multi-agent orchestrator.

Every user turn, from chat, uploaded audio, websocket call mode, or OpenAI
Realtime transcription, goes through this module.
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Dict, Optional

from config import logger
from src.agents import Orchestrator
from src.orchestration import (
    CallEventBus,
    Session,
    StreamEvent,
    reset_current_bus,
    session_manager,
    set_current_bus,
)
from src.schemas import CallState, CallStatus, CustomerProfile


_ORCHESTRATOR: Optional[Orchestrator] = None


def get_orchestrator() -> Orchestrator:
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        logger.info("Initialising Orchestrator (cold start)")
        _ORCHESTRATOR = Orchestrator()
    return _ORCHESTRATOR


def _run_in_thread(state: CallState, bus: CallEventBus) -> CallState:
    """Run the orchestrator with the event bus bound to the current context."""
    token = set_current_bus(bus)
    try:
        return get_orchestrator().process_call(state)
    except Exception as exc:
        logger.exception("Orchestration error in thread")
        state.status = CallStatus.FAILED
        state.outcome = "failed"
        state.response_text = "Traitement indisponible. Vérifiez le service et les modèles audio locaux."
        bus.emit_error(state.response_text)
        bus.close()
        return state
    finally:
        reset_current_bus(token)


def _state_from_session(
    session: Session,
    *,
    user_text: str = "",
    audio_path: Optional[str] = None,
    channel: str = "chat",
    call_id: Optional[str] = None,
) -> CallState:
    state = CallState(
        audio_path=audio_path,
        transcript=user_text if not audio_path else "",
        channel=channel,
    )

    effective_call_id = call_id or (session.call_ids[-1] if session.call_ids else None)
    if effective_call_id:
        state.call_id = effective_call_id
        try:
            previous_status = CallStatus(session.status)
        except ValueError:
            previous_status = CallStatus.IN_PROGRESS
        state.status = (
            previous_status
            if previous_status in {CallStatus.IN_PROGRESS, CallStatus.WAITING_FOR_USER}
            else CallStatus.IN_PROGRESS
        )

    if session.customer:
        state.customer = CustomerProfile(**session.customer.model_dump(exclude_none=True))

    state.pending_intent = session.pending_intent
    state.pending_entities = dict(session.pending_entities or {})
    state.retries = session.retries
    state.conversation_history = [message.to_dict() for message in session.messages]
    return state


def _escalated_state_from_session(
    session: Session,
    *,
    user_text: str = "",
    channel: str = "chat",
    call_id: Optional[str] = None,
) -> CallState:
    """Return a terminal no-op state once a call is handed off to a human."""
    state = CallState(
        call_id=call_id or (session.call_ids[-1] if session.call_ids else ""),
        transcript=user_text,
        channel=channel,
        status=CallStatus.ESCALATED,
        outcome="escalated",
        escalated=True,
        escalation_reason="Call already handed off to a human operator.",
        handoff_summary=session.handoff_summary,
    )
    state.customer = session.customer
    state.conversation_history = [message.to_dict() for message in session.messages]
    return state


def _session_is_escalated(session: Session) -> bool:
    return session.escalated or session.status == CallStatus.ESCALATED.value


def _persist_turn(session: Session, final_state: CallState) -> None:
    if session.escalated and final_state.status != CallStatus.ESCALATED:
        logger.warning(
            f"Refusing to persist non-escalated turn after handoff: "
            f"session={session.session_id} call_id={final_state.call_id} "
            f"status={final_state.status.value}"
        )
        return

    if final_state.transcript:
        session.add_message("user", final_state.transcript, channel=final_state.channel)
    if final_state.response_text:
        session.add_message(
            "assistant",
            final_state.response_text,
            audio_path=final_state.response_audio_path,
            escalated=final_state.escalated,
            channel=final_state.channel,
        )

    session.customer = final_state.customer
    session.status = final_state.status.value
    session.retries = final_state.retries
    if not session.call_ids or session.call_ids[-1] != final_state.call_id:
        session.call_ids.append(final_state.call_id)

    if any(result.get("success") for result in final_state.tool_results):
        session.retries = 0

    if final_state.status == CallStatus.WAITING_FOR_USER:
        session.pending_intent = final_state.pending_intent or final_state.intent
        session.pending_entities = dict(final_state.pending_entities or final_state.entities)
    elif final_state.status in {
        CallStatus.RESOLVED,
        CallStatus.ESCALATED,
        CallStatus.FAILED,
    }:
        session.pending_intent = None
        session.pending_entities = {}

    if final_state.escalated:
        session.escalated = True
        session.handoff_summary = final_state.handoff_summary


async def run_turn_streaming(
    session: Session,
    *,
    user_text: str = "",
    audio_path: Optional[str] = None,
    channel: str = "chat",
) -> AsyncIterator[StreamEvent]:
    """
    Run one local orchestrator turn and yield events as they happen.

    The session holds the sticky call_id, customer profile, and any pending
    intent such as "subscription_info waiting for a phone number".
    """
    if _session_is_escalated(session):
        state = _escalated_state_from_session(
            session,
            user_text=user_text,
            channel=channel,
        )
        logger.info(
            f"Ignoring streaming turn for escalated call: session={session.session_id} "
            f"call_id={state.call_id} channel={channel}"
        )
        yield StreamEvent(
            type="done",
            data={
                "outcome": state.outcome,
                "call_id": state.call_id,
                "status": state.status.value,
                "escalated": True,
                "response_text": "",
            },
        )
        return

    loop = asyncio.get_running_loop()
    bus = CallEventBus(loop=loop)
    state = _state_from_session(
        session,
        user_text=user_text,
        audio_path=audio_path,
        channel=channel,
    )

    logger.info(
        f"Turn received: session={session.session_id} call_id={state.call_id} "
        f"channel={channel}"
    )

    worker = loop.run_in_executor(None, _run_in_thread, state, bus)
    final_state: Optional[CallState] = None

    try:
        async for event in bus.stream():
            yield event
    finally:
        try:
            final_state = await worker
        except Exception as exc:
            logger.exception("Thread join failed")
            yield StreamEvent(type="error", message=str(exc), data={"error": str(exc)})
            return

    if final_state is not None:
        _persist_turn(session, final_state)
        logger.info(
            f"Turn complete: session={session.session_id} call_id={final_state.call_id} "
            f"status={final_state.status.value} outcome={final_state.outcome}"
        )


async def run_turn_blocking(
    session: Session,
    *,
    user_text: str = "",
    audio_path: Optional[str] = None,
    channel: str = "chat",
    call_id: Optional[str] = None,
) -> CallState:
    """Run one local orchestrator turn and wait for completion."""
    if _session_is_escalated(session):
        state = _escalated_state_from_session(
            session,
            user_text=user_text,
            channel=channel,
            call_id=call_id,
        )
        logger.info(
            f"Ignoring blocking turn for escalated call: session={session.session_id} "
            f"call_id={state.call_id} channel={channel}"
        )
        return state

    loop = asyncio.get_running_loop()
    bus = CallEventBus(loop=loop)
    state = _state_from_session(
        session,
        user_text=user_text,
        audio_path=audio_path,
        channel=channel,
        call_id=call_id,
    )

    logger.info(
        f"Forwarding transcript to local orchestrator: session={session.session_id} "
        f"call_id={state.call_id} channel={channel}"
    )

    final_state = await loop.run_in_executor(None, _run_in_thread, state, bus)
    _persist_turn(session, final_state)
    return final_state


def _state_payload(session: Session, final_state: CallState) -> Dict[str, Any]:
    return {
        "exact_reply": final_state.exact_reply,
        "reply_audio": final_state.response_audio_path if final_state.exact_reply else None,
        "success": final_state.status != CallStatus.FAILED,
        "error": final_state.response_text if final_state.status == CallStatus.FAILED else None,
        "session_id": session.session_id,
        "call_id": final_state.call_id,
        "status": final_state.status.value,
        "response": final_state.response_text
        or "Desole, je n'ai pas pu generer une reponse.",
        "transcript": final_state.transcript,
        "intent": final_state.intent,
        "entities": final_state.entities,
        "tool_calls": final_state.tool_calls,
        "tool_results": final_state.tool_results,
        "agent_events": [
            event.model_dump(mode="json")
            if hasattr(event, "model_dump")
            else event
            for event in final_state.events
        ],
        "escalated": final_state.escalated,
        "escalation_reason": final_state.escalation_reason,
        "handoff_summary": final_state.handoff_summary,
        "outcome": final_state.outcome,
    }


async def process_user_turn(
    *,
    session_id: Optional[str] = None,
    call_id: Optional[str] = None,
    user_text: str,
    channel: str,
) -> Dict[str, Any]:
    """Unified backend entry point for every text transcript turn."""
    if call_id:
        session = session_manager.get_by_call_id(call_id)
        if session is None:
            session = session_manager.get_or_create(session_id)
    else:
        session = session_manager.get_or_create(session_id)

    if _session_is_escalated(session):
        call_id_value = call_id or (session.call_ids[-1] if session.call_ids else "")
        logger.info(
            f"Ignoring turn for escalated call: session={session.session_id} "
            f"call_id={call_id_value}"
        )
        return {
            "success": True,
            "session_id": session.session_id,
            "call_id": call_id_value,
            "status": CallStatus.ESCALATED.value,
            "response": "",
            "transcript": user_text,
            "intent": None,
            "entities": {},
            "tool_calls": [],
            "tool_results": [],
            "agent_events": [],
            "escalated": True,
            "escalation_reason": "Call already handed off to a human operator.",
            "handoff_summary": session.handoff_summary,
            "outcome": "escalated",
        }

    logger.info("Received voice turn")
    logger.info("Forwarding transcript to local orchestrator")

    try:
        final_state = await run_turn_blocking(
            session,
            user_text=user_text,
            channel=channel,
            call_id=call_id,
        )
        logger.info(
            f"Status: {final_state.status.value}, outcome={final_state.outcome}, "
            f"call_id={final_state.call_id}"
        )
        return _state_payload(session, final_state)
    except Exception as exc:
        logger.exception("process_user_turn failed")
        return {
            "success": False,
            "session_id": session.session_id,
            "call_id": call_id or "",
            "status": CallStatus.FAILED.value,
            "response": (
                "Desole, je rencontre un probleme technique. "
                "Transfert non confirmé."
            ),
            "transcript": user_text,
            "error": "Processing failed",
        }


async def process_realtime_turn(
    session_id: Optional[str] = None,
    message: str = "",
    language: str = "fr",
) -> Dict[str, Any]:
    """Compatibility wrapper for the old Realtime tool bridge."""
    return await process_user_turn(
        session_id=session_id,
        user_text=message,
        channel="realtime",
    )


async def finalize_call(
    *, call_id: Optional[str] = None, session_id: Optional[str] = None
) -> Dict[str, Any]:
    """Finalize a user-ended call, persist its report, and return timeline events."""
    session = session_manager.get_by_call_id(call_id) if call_id else None
    if session is None:
        session = session_manager.get(session_id) if session_id else None
    if session is None:
        raise ValueError("Call session not found")

    effective_call_id = call_id or (session.call_ids[-1] if session.call_ids else None)
    if not effective_call_id:
        raise ValueError("No call has started for this session")

    state = _state_from_session(session, channel="realtime", call_id=effective_call_id)
    loop = asyncio.get_running_loop()
    final_state = await loop.run_in_executor(None, get_orchestrator().finalize_call, state)
    _persist_turn(session, final_state)
    return _state_payload(session, final_state)
