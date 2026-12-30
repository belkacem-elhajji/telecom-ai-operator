"""
src/agents/base.py
-------------------
Common base class for every agent. Each agent gets:
    - a unique `name`
    - an `MCPClient` configured for its identity (so the auth gate applies)
    - a `logger`-style helper that also appends to the CallState event timeline
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from config import logger
from src.mcp_server import MCPClient
from src.orchestration.event_bus import get_current_bus
from src.schemas import CallState


class Agent(ABC):
    name: str = "base_agent"

    def __init__(self) -> None:
        self.mcp = MCPClient(self.name)

    # ------------------------------------------------------------------
    @abstractmethod
    def run(self, state: CallState) -> CallState:
        """Mutate and return the call state."""
        raise NotImplementedError

    # ------------------------------------------------------------------
    def _emit(self, state: CallState, message: str, **data) -> None:
        """Append to the visible UI timeline, log, AND push to the streaming bus if any."""
        state.log(self.name, message, **data)
        logger.debug(f"[{self.name}] event")
        bus = get_current_bus()
        if bus is not None:
            bus.emit_agent(self.name, message, **data)
