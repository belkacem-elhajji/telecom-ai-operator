"""
tests/test_intent_fallback.py
-----------------------------
Tests for deterministic intent fallback paths.
"""
from __future__ import annotations

from src.agents.intent_agent import IntentAgent
from src.schemas import CallState
from src.schemas.intent import Intent


def test_explicit_human_request_does_not_need_llm():
    state = CallState(transcript="Je veux parler a un conseiller humain maintenant.")

    result = IntentAgent().run(state)

    assert result.intent == Intent.HUMAN_REQUEST.value
    assert result.intent_confidence == 1.0


def test_phone_only_fallback_extracts_customer_lookup():
    state = CallState(transcript="0600000000")

    result = IntentAgent()._fallback_intent(state)

    assert result.intent == Intent.CUSTOMER_LOOKUP.value
    assert result.entities == {"phone_number": "0600000000"}
