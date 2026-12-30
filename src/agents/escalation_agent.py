"""
src/agents/escalation_agent.py
-------------------------------
Decides whether the call must be handed off to a human, and if yes,
prepares the structured summary and dispatches the handoff via MCP.
"""
from __future__ import annotations


from config import settings
from src.agents.base import Agent
from src.schemas import CallState, CallStatus
from src.schemas.intent import Intent


from src.language import normalize as _normalise_text, declines, human_request


class EscalationAgent(Agent):
    name = "escalation_agent"

    # ------------------------------------------------------------------
    def should_escalate(self, state: CallState) -> tuple[bool, str]:
        transcript_low = _normalise_text(state.transcript)

        if declines(state.transcript):
            return False, ""
        # 1. Explicit human request
        if state.intent == Intent.HUMAN_REQUEST.value:
            return True, "Customer explicitly requested a human operator."
        if human_request(transcript_low):
            return True, "Customer explicitly requested a human operator."

        # 2. Frustration keywords
        for kw in settings.frustration_keyword_list:
            norm_kw = _normalise_text(kw)
            if norm_kw and norm_kw in transcript_low:
                return True, f"Frustration keyword detected: {kw!r}"

        # 3. Tool retries exceeded
        if state.retries >= settings.max_tool_retries:
            return True, f"Tool retries exceeded ({state.retries})"

        # 4. Unknown intent with non-trivial utterance
        if (
            state.intent in (Intent.UNKNOWN.value, None)
            and not state.audio_path and state.channel != "realtime"
            and len(state.transcript.split()) > 6
        ):
            return True, "Intent unclear on a non-trivial request."

        # 5. Low confidence + complaint
        if (
            state.intent == Intent.COMPLAINT.value
            and state.intent_confidence < 0.4
        ):
            return True, "Low-confidence complaint classification."

        return False, ""

    # ------------------------------------------------------------------
    def run(self, state: CallState) -> CallState:
        escalate, reason = self.should_escalate(state)
        if not escalate:
            self._emit(state, "✅ No escalation needed")
            return state

        self._emit(state, f"🚨 Escalation triggered: {reason}")

        # Queue first without waiting for any external summary or provider retries.
        summary = f"{reason}\nIntent: {state.intent}\nMessage: {state.transcript[:500]}"
        # Fire MCP handoff
        result = self.mcp.call(
            "handoff_to_human",
            {
                "call_id": state.call_id,
                "customer_id": state.customer.customer_id,
                "reason": reason,
                "summary": summary,
                "transcript": state.transcript,
            },
        )
        state.tool_results.append(result.model_dump())
        if not result.success or not (result.output or {}).get("queued"):
            state.status = CallStatus.FAILED
            state.outcome = "failed"
            self._emit(state, "Human queue unavailable")
            return state
        state.handoff_summary = summary
        state.escalation_reason = reason
        state.escalated = True
        state.status = CallStatus.ESCALATED
        state.outcome = "escalated"
        self._emit(state, "📞➡️👤 Call queued for human operator", summary=summary)

        # Dedicated streaming event
        from src.orchestration.event_bus import get_current_bus
        bus = get_current_bus()
        if bus is not None:
            bus.emit_escalation(reason=reason, summary=summary)
        return state
