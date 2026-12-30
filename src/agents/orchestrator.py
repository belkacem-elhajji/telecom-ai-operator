"""
src/agents/orchestrator.py
---------------------------
The supervisor. Holds references to all the other agents, decides which one
runs next, and exposes a single `process_call` method to the UI.

This is the deterministic orchestration. The LangGraph state machine
(src/orchestration/graph.py) wraps it as an alternative, more declarative
implementation. Either can be plugged into `app.py`.
"""
from __future__ import annotations

from datetime import datetime

from src.agents.action_agent import ActionAgent
from src.agents.base import Agent
from src.agents.escalation_agent import EscalationAgent
from src.agents.intent_agent import IntentAgent
from src.agents.reporter_agent import ReporterAgent
from src.agents.tool_agent import ToolAgent
from src.agents.voice_agent import VoiceAgent
from src.schemas import CallState, CallStatus
from src.schemas.intent import Intent


class Orchestrator(Agent):
    name = "orchestrator"

    def __init__(self) -> None:
        super().__init__()
        self.voice = VoiceAgent()
        self.intent = IntentAgent()
        self.tool = ToolAgent()
        self.action = ActionAgent()
        self.escalation = EscalationAgent()
        self.reporter = ReporterAgent()

    # ------------------------------------------------------------------
    def _emit_done(self, state: CallState) -> None:
        """Send the final streaming event for every process_call exit path."""
        from src.orchestration.event_bus import get_current_bus

        bus = get_current_bus()
        if bus is not None:
            bus.emit_done(
                outcome=state.outcome,
                call_id=state.call_id,
                status=state.status.value,
                escalated=state.escalated,
                response_text=state.response_text,
            )

    # ------------------------------------------------------------------
    def _finalize(self, state: CallState, persist: bool = True) -> CallState:
        """Persist terminal artifacts, emit the final turn event, then close streams."""
        terminal = state.status in {
            CallStatus.RESOLVED,
            CallStatus.ESCALATED,
            CallStatus.FAILED,
        }
        if terminal:
            existing = [
                (item.get("role"), item.get("content"))
                for item in state.conversation_history
            ]
            if state.transcript and ("user", state.transcript) not in existing:
                state.conversation_history.append(
                    {
                        "role": "user",
                        "content": state.transcript,
                        "timestamp": datetime.utcnow().isoformat(),
                        "metadata": {"channel": state.channel},
                    }
                )
            if state.response_text and ("assistant", state.response_text) not in existing:
                state.conversation_history.append(
                    {
                        "role": "assistant",
                        "content": state.response_text,
                        "timestamp": datetime.utcnow().isoformat(),
                        "metadata": {
                            "channel": state.channel,
                            "escalated": state.escalated,
                            "audio_path": state.response_audio_path,
                        },
                    }
                )
        if persist:
            state = self.reporter.run(state)
        if terminal:
            self._emit(state, f"Call ended (status={state.status.value})")
        else:
            self._emit(state, f"Turn complete (status={state.status.value})")
        self._emit_done(state)
        return state

    def finalize_call(self, state: CallState) -> CallState:
        """Close an explicitly ended call and always generate its artifacts."""
        if state.status not in {CallStatus.ESCALATED, CallStatus.FAILED}:
            state.status = CallStatus.RESOLVED
            state.outcome = "resolved"
        return self._finalize(state, persist=True)

    # ------------------------------------------------------------------
    def _requires_customer(self, intent: str | None) -> bool:
        return intent in {
            Intent.SUBSCRIPTION_INFO.value,
            Intent.COMPLAINT.value,
            Intent.APPOINTMENT_BOOK.value,
            Intent.APPOINTMENT_CHECK.value,
        }

    # ------------------------------------------------------------------
    def _resume_pending_intent_after_lookup(self, state: CallState) -> CallState:
        if not state.pending_intent:
            return state
        if state.intent != Intent.CUSTOMER_LOOKUP.value:
            return state
        if not state.customer.customer_id:
            return state

        resumed_intent = state.pending_intent
        self._emit(
            state,
            f"Continuing pending intent: {resumed_intent}",
            pending_intent=resumed_intent,
        )
        state.intent = resumed_intent
        state.entities = {**state.pending_entities, **state.entities}
        state.pending_intent = None
        state.pending_entities = {}
        return state

    # ------------------------------------------------------------------
    def _detect_request_complete(self, state: CallState) -> bool:
        """Heuristic: is the customer's request satisfied?
        
        Returns True only if we have a confident tool result or an explicit 
        resolution signal. Otherwise, the call should be WAITING_FOR_USER.
        """
        if state.escalated:
            return True

        if state.intent == Intent.GOODBYE.value:
            return True

        successful_tools = {
            result.get("tool_name")
            for result in state.tool_results
            if result.get("success")
        }
        completion_tools = {
            Intent.CUSTOMER_LOOKUP.value: {"lookup_customer"},
            Intent.SUBSCRIPTION_INFO.value: {"get_service_status", "get_subscription_status"},
            Intent.COMPLAINT.value: {"create_ticket"},
            Intent.APPOINTMENT_BOOK.value: {"create_appointment"},
            Intent.APPOINTMENT_CHECK.value: {"check_appointment"},
            Intent.FAQ.value: {"retrieve_faq"},
        }.get(state.intent or "")

        if completion_tools:
            return bool(successful_tools & completion_tools)

        return False

    # ------------------------------------------------------------------
    def process_call(self, state: CallState) -> CallState:
        """End-to-end orchestration for one customer turn."""
        # Mark as IN_PROGRESS, not RESOLVED (we'll decide that later)
        if state.status == CallStatus.NEW:
            state.status = CallStatus.IN_PROGRESS
            self._emit(state, "Call started", call_id=state.call_id, channel=state.channel)
        else:
            self._emit(state, "continuing same call", call_id=state.call_id, channel=state.channel)

        # 1. STT (only if there is audio to transcribe)
        if state.audio_path and not state.transcript:
            state = self.voice.transcribe(state)

        if not state.transcript.strip():
            self._emit(state, "Empty transcript")
            state.intent = "unknown"
            state = self.escalation.run(state)
            state = self.voice.respond(state)
            if not state.escalated:
                state.status = CallStatus.FAILED
                state.outcome = "failed"
            return self._finalize(state, persist=True)

        # 2. NLU
        self._emit(state, "🧠 Classifying intent…")
        state = self.intent.run(state)
        if state.provider_failed:
            return self._finalize(self.voice.respond(state), persist=True)
        if (
            state.pending_intent
            and state.intent == Intent.CUSTOMER_LOOKUP.value
            and self._requires_customer(state.pending_intent)
        ):
            self._emit(
                state,
                f"Identification received for pending intent: {state.pending_intent}",
                pending_intent=state.pending_intent,
            )
        self._emit(state, f"🎯 Intent: {state.intent} (conf={state.intent_confidence:.2f})")

        # 3. Early escalation check (frustration / human request)
        escalate_early, reason = self.escalation.should_escalate(state)
        if escalate_early:
            self._emit(state, f"Escalation: Early escalation ({reason})")
            state = self.escalation.run(state)
            state = self.voice.respond(state)
            return self._finalize(state, persist=True)

        # 4. Up to 2 tool turns (sometimes lookup_customer THEN the real call)
        for turn_num in range(2):
            self._emit(state, f"🛠️ Selecting next tool (turn {turn_num+1})…")
            state = self.tool.run(state)
            executed = {r["tool_name"] for r in state.tool_results}
            queued = {tc["tool_name"] for tc in state.tool_calls}
            
            if queued:
                self._emit(state, f"📌 Tool selected: {', '.join(queued)}")
            else:
                self._emit(state, "↪️ No tool needed at this step")
            
            if not queued - executed:
                break
            
            self._emit(state, f"⚡ Executing {', '.join(queued)}…")
            state = self.action.run(state)
            state = self._resume_pending_intent_after_lookup(state)
            
            # Log tool results
            for result in state.tool_results[-1:]:  # Last result
                tool_name = result.get("tool_name", "unknown")
                success = result.get("success", False)
                if success:
                    self._emit(state, f"✅ Tool succeeded: {tool_name}")
                    if result.get("output"):
                        self._emit(state, f"Result: {result['output']}")
                else:
                    self._emit(state, f"❌ Tool failed: {tool_name}")
            
            if state.retries > 0 or self._detect_request_complete(state):
                break

        # 5. Re-check escalation after tool execution
        self._emit(state, "🧠 Final escalation check…")
        state = self.escalation.run(state)
        if state.escalated:
            self._emit(state, "✅ Escalation needed")
        else:
            self._emit(state, "✅ No escalation needed")

        # 6. Voice response
        self._emit(state, "💬 Drafting voice response…")
        state = self.voice.respond(state)
        self._emit(state, f"🗣️ {state.response_text[:100]}{'...' if len(state.response_text) > 100 else ''}")

        if state.status == CallStatus.FAILED:
            return self._finalize(state, persist=True)

        # 7. Determine final status
        #    - If escalated, mark as ESCALATED
        #    - If request is complete (tool executed), mark as RESOLVED
        #    - Otherwise, WAITING_FOR_USER (system asked for more info)
        if state.escalated:
            state.status = CallStatus.ESCALATED
            state.outcome = "escalated"
            self._emit(state, f"Status: {state.status.value} (escalated)")
        elif self._requires_customer(state.intent) and not state.customer.customer_id:
            state.status = CallStatus.WAITING_FOR_USER
            state.outcome = "waiting_for_user"
            state.pending_intent = state.intent
            state.pending_entities = dict(state.entities)
            self._emit(
                state,
                f"Status: {state.status.value} (waiting for customer identifier)",
                pending_intent=state.pending_intent,
            )
        elif self._detect_request_complete(state):
            state.status = CallStatus.RESOLVED
            state.outcome = "resolved"
            self._emit(state, f"Status: {state.status.value} (request complete)")
        else:
            # Assistant asked for more info or clarification
            state.status = CallStatus.WAITING_FOR_USER
            state.outcome = "waiting_for_user"
            self._emit(state, f"Status: {state.status.value} (waiting for next user input)")

        return self._finalize(
            state,
            persist=state.status in {
                CallStatus.RESOLVED,
                CallStatus.ESCALATED,
                CallStatus.FAILED,
            },
        )

    # Required by the Agent ABC
    def run(self, state: CallState) -> CallState:
        return self.process_call(state)
