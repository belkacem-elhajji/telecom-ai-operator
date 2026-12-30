"""
src/agents/reporter_agent.py
-----------------------------
Persists the full call state as artifacts (JSON state + Markdown report).
"""
from __future__ import annotations

from src.agents.base import Agent
from src.schemas import CallState


class ReporterAgent(Agent):
    name = "reporter_agent"

    def run(self, state: CallState) -> CallState:
        self._emit(state, "📦 Persisting artifacts…")

        # 1. Dump JSON state
        store_res = self.mcp.call(
            "log_call_artifact",
            {"call_id": state.call_id, "payload": state.model_dump(mode="json")},
        )
        state.tool_results.append(store_res.model_dump())

        # 2. Compile Markdown report
        rep_res = self.mcp.call("compile_report", {"call_id": state.call_id})
        state.tool_results.append(rep_res.model_dump())

        if rep_res.success and isinstance(rep_res.output, dict):
            self._emit(state, "Report saved locally")
        return state
