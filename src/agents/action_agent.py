"""
src/agents/action_agent.py
---------------------------
Executes the tool call prepared by the Tool Agent, going through the MCP
authorization gate. Updates customer profile when relevant.
"""
from __future__ import annotations

from src.agents.base import Agent
from src.schemas import CallState, CustomerProfile, ToolCall, ToolResult


class ActionAgent(Agent):
    name = "action_agent"

    def run(self, state: CallState) -> CallState:
        if not state.tool_calls:
            self._emit(state, "⚠️  No tool call to execute")
            return state

        # Execute the last queued, unexecuted tool call
        executed_names = {r["tool_name"] for r in state.tool_results}
        pending = next(
            (
                tc for tc in reversed(state.tool_calls)
                if tc["tool_name"] not in executed_names
                or tc["tool_name"] == "lookup_customer"  # may be re-run
            ),
            None,
        )
        if pending is None:
            self._emit(state, "✅ All queued tool calls already executed")
            return state

        envelope = ToolCall(**pending)
        self._emit(state, f"⚡ Executing {envelope.tool_name}…", arguments=envelope.arguments)

        # Structured event for streaming clients
        from src.orchestration.event_bus import get_current_bus
        bus = get_current_bus()
        if bus is not None:
            bus.emit_tool_call(envelope.tool_name, envelope.arguments)

        result: ToolResult = self.mcp.call_envelope(envelope)
        state.tool_results.append(result.model_dump())

        if bus is not None:
            bus.emit_tool_result(
                envelope.tool_name,
                success=result.success,
                output=result.output if isinstance(result.output, dict) else None,
                error=result.error,
            )

        if not result.success:
            state.retries += 1
            self._emit(state, f"❌ Tool failed: {result.error}")
            return state

        self._emit(state, f"✅ Tool succeeded: {envelope.tool_name}", output=result.output)

        # Side-effect: hydrate customer profile when we just identified them
        if envelope.tool_name == "lookup_customer" and isinstance(result.output, dict):
            if result.output.get("found"):
                state.customer = CustomerProfile(
                    customer_id=result.output.get("customer_id"),
                    full_name=result.output.get("full_name"),
                    phone_number=result.output.get("phone_number"),
                    city=result.output.get("city"),
                )
                self._emit(
                    state,
                    f"👤 Customer identified: {state.customer.full_name} (id={state.customer.customer_id})",
                )
        return state
