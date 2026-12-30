"""
src/agents/intent_agent.py
---------------------------
Classifies the customer intent and extracts entities using structured output.
"""
from __future__ import annotations

import re

from src.agents.base import Agent
from src.schemas import CallState
from src.schemas.intent import Intent, IntentResult
from config import settings
from src.utils import llm, prompts


from src.language import normalize as _normalise_text, declines, human_request


class IntentAgent(Agent):
    name = "intent_agent"

    def run(self, state: CallState) -> CallState:
        if not state.transcript.strip():
            self._emit(state, "⚠️  Empty transcript — skipping NLU")
            state.intent = "unknown"
            state.intent_confidence = 0.0
            return state

        self._emit(state, "🧠 Classifying intent…")
        if declines(state.transcript):
            state.intent = Intent.UNKNOWN.value
            state.entities = {}
            state.pending_intent = None
            state.pending_entities = {}
            return state
        if human_request(state.transcript):
            state.intent = Intent.HUMAN_REQUEST.value
            state.intent_confidence = 1.0
            state.entities = {}
            return state

        # Only repeat a pending identification question, never a completed action.
        if (state.pending_intent in {Intent.SUBSCRIPTION_INFO.value, Intent.COMPLAINT.value,
                                     Intent.APPOINTMENT_BOOK.value, Intent.APPOINTMENT_CHECK.value}
                and not state.customer.customer_id):
            request = _normalise_text(state.transcript)
            if request in {"comment", "pardon", "repete", "repetez", "tu peux repeter",
                           "vous pouvez repeter", "pouvez vous repeter", "عاود", "عاود عافاك",
                           "شنو", "3awed", "3awed 3afak"}:
                state.intent = state.pending_intent
                state.intent_confidence = 1.0
                state.entities = dict(state.pending_entities)
                return state
            if settings.fictional_data and re.fullmatch(r"0(?:[ .-]*\d){9}[.]?", state.transcript.strip()):
                number = re.sub(r"\D", "", state.transcript)
                if number == "0600000000":
                    state.intent = Intent.CUSTOMER_LOOKUP.value
                    state.intent_confidence = 1.0
                    state.entities = {"phone_number": number}
                    return state

        if settings.offline_demo:
            from src.demo import classify
            return classify(self._fallback_intent(state), _normalise_text(state.transcript))

        messages = [
            {"role": "system", "content": prompts.INTENT_AGENT_SYSTEM},
            {"role": "user", "content": f"Customer utterance:\n{state.transcript}"},
        ]
        try:
            result: IntentResult = llm.chat_structured(messages, IntentResult, temperature=0.0)
        except Exception:
            state.provider_failed = True
            self._emit(state, "Language service unavailable")
            return state

        state.intent = result.intent.value
        state.intent_confidence = result.confidence
        state.entities = result.entities.model_dump(exclude_none=True)
        self._emit(
            state,
            f"🎯 Intent: {state.intent} (conf={state.intent_confidence:.2f})",
            entities=state.entities,
        )
        return state

    def _fallback_intent(self, state: CallState) -> CallState:
        text = _normalise_text(state.transcript)
        phone_match = re.search(r"(?:\+?212|0)[\s.-]*[67](?:[\s.-]*\d){8}", state.transcript)

        if human_request(text):
            state.intent = Intent.HUMAN_REQUEST.value
            state.intent_confidence = 1.0
            state.entities = {}
        elif phone_match:
            state.intent = Intent.CUSTOMER_LOOKUP.value
            state.intent_confidence = 0.9
            state.entities = {"phone_number": re.sub(r"\D", "", phone_match.group(0))}
        elif "rendez-vous" in text or "rendez vous" in text or "rdv" in text:
            check_words = ("verifier", "consulter", "voir", "quel", "quand", "statut")
            state.intent = (
                Intent.APPOINTMENT_CHECK.value
                if any(word in text for word in check_words)
                else Intent.APPOINTMENT_BOOK.value
            )
            state.intent_confidence = 0.85
            state.entities = {}
        elif any(phrase in text for phrase in ("merci au revoir", "au revoir", "aurevoir", "bonne journee")):
            state.intent = Intent.GOODBYE.value
            state.intent_confidence = 0.95
            state.entities = {}
        else:
            state.intent = Intent.UNKNOWN.value
            state.intent_confidence = 0.0
            state.entities = {}

        self._emit(
            state,
            f"Fallback intent: {state.intent} (conf={state.intent_confidence:.2f})",
            entities=state.entities,
        )
        return state
