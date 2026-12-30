"""
src/orchestration/event_bus.py
-------------------------------
A lightweight per-call event bus that lets agents emit events while running,
and lets API consumers (FastAPI WebSocket / SSE handlers) consume them.

Design
======
- One `CallEventBus` per call.
- Synchronous agents call `bus.emit(...)`. The event is dropped into an
  `asyncio.Queue` (thread-safe via `loop.call_soon_threadsafe`).
- Async consumers `await bus.stream()` to receive events as they happen.
- A sentinel `END` event signals the call is finished.

The bus is OPTIONAL: agents that have no bus configured simply skip emission,
so the existing CLI/Gradio paths keep working untouched.
"""
from __future__ import annotations

import asyncio
import contextvars
from datetime import datetime
from typing import AsyncIterator, Optional

from pydantic import BaseModel, Field


# =============================================================================
# Event model
# =============================================================================
class StreamEvent(BaseModel):
    """One streaming event sent from the orchestrator/agents to the client."""

    type: str                                # "agent_event" | "transcript" | "response_chunk" | "tool_call" | "tool_result" | "escalation" | "done" | "error"
    agent: Optional[str] = None
    message: Optional[str] = None
    data: dict = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    def to_sse(self) -> str:
        """Render the event for Server-Sent Events transport."""
        return f"data: {self.model_dump_json()}\n\n"


# =============================================================================
# Event bus
# =============================================================================
class CallEventBus:
    """Per-call event bus. Producer-consumer queue around asyncio."""

    END_TYPE = "done"

    def __init__(self, loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
        self._loop = loop or asyncio.get_event_loop()
        self._queue: asyncio.Queue[StreamEvent] = asyncio.Queue()
        self._closed = False

    # ------------------------------------------------------------------
    # Producer side (called from sync agent code)
    # ------------------------------------------------------------------
    def emit(self, event: StreamEvent) -> None:
        """Thread-safe emit. Safe to call from a synchronous worker thread."""
        if self._closed:
            return
        try:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, event)
        except RuntimeError:
            # Loop closed — drop silently rather than crash the agent
            pass

    def emit_agent(self, agent: str, message: str, **data) -> None:
        self.emit(StreamEvent(type="agent_event", agent=agent, message=message, data=data))

    def emit_transcript(self, text: str) -> None:
        self.emit(StreamEvent(type="transcript", message=text, data={"text": text}))

    def emit_response(self, text: str, final: bool = True) -> None:
        self.emit(StreamEvent(
            type="response_chunk",
            message=text,
            data={"text": text, "final": final},
        ))

    def emit_tool_call(self, tool: str, arguments: dict) -> None:
        self.emit(StreamEvent(
            type="tool_call",
            data={"tool": tool, "arguments": arguments},
        ))

    def emit_tool_result(self, tool: str, success: bool, output: dict | None = None, error: str | None = None) -> None:
        self.emit(StreamEvent(
            type="tool_result",
            data={"tool": tool, "success": success, "output": output, "error": error},
        ))

    def emit_escalation(self, reason: str, summary: str) -> None:
        self.emit(StreamEvent(
            type="escalation",
            data={"reason": reason, "summary": summary},
        ))

    def emit_audio_ready(self, path: str) -> None:
        self.emit(StreamEvent(type="audio_ready", data={"path": path}))

    def emit_done(self, outcome: str, **data) -> None:
        self.emit(StreamEvent(type=self.END_TYPE, data={"outcome": outcome, **data}))

    def emit_error(self, error: str) -> None:
        self.emit(StreamEvent(type="error", message=error, data={"error": error}))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._loop.call_soon_threadsafe(
                self._queue.put_nowait,
                StreamEvent(type="__close__"),
            )
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Consumer side (called from async FastAPI handlers)
    # ------------------------------------------------------------------
    async def stream(self) -> AsyncIterator[StreamEvent]:
        """Yield events until a `done` or `__close__` event is received."""
        while True:
            event = await self._queue.get()
            if event.type == "__close__":
                return
            yield event
            if event.type == self.END_TYPE:
                return


# =============================================================================
# Context propagation
# =============================================================================
# A contextvar lets the agents discover "their" event bus without changing
# their function signatures everywhere.
_current_bus: contextvars.ContextVar[Optional[CallEventBus]] = contextvars.ContextVar(
    "_current_bus", default=None
)


def set_current_bus(bus: Optional[CallEventBus]) -> contextvars.Token:
    return _current_bus.set(bus)


def reset_current_bus(token: contextvars.Token) -> None:
    _current_bus.reset(token)


def get_current_bus() -> Optional[CallEventBus]:
    return _current_bus.get()
