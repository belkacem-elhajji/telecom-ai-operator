"""
tests/test_escalation_logic.py
-------------------------------
Tests for the Escalation Agent's `should_escalate` decision logic.
Does NOT call the LLM — exercises pure rules.

Run:
    pytest tests/test_escalation_logic.py -v
"""
from __future__ import annotations

from src.agents.escalation_agent import EscalationAgent
from src.schemas import CallState
from src.schemas.intent import Intent


def _state(transcript: str, intent: Intent = Intent.UNKNOWN, **kwargs) -> CallState:
    s = CallState(transcript=transcript)
    s.intent = intent.value
    s.intent_confidence = kwargs.get("confidence", 0.5)
    s.retries = kwargs.get("retries", 0)
    return s


def test_explicit_human_request_escalates():
    agent = EscalationAgent()
    escalate, reason = agent.should_escalate(
        _state("Je veux parler à un humain", intent=Intent.HUMAN_REQUEST)
    )
    assert escalate is True
    assert "human" in reason.lower() or "requested" in reason.lower()


def test_frustration_keyword_escalates():
    agent = EscalationAgent()
    escalate, _ = agent.should_escalate(
        _state("Votre service est inadmissible !", intent=Intent.COMPLAINT, confidence=0.9)
    )
    assert escalate is True


def test_too_many_retries_escalate():
    agent = EscalationAgent()
    escalate, reason = agent.should_escalate(
        _state("Quelque chose ne marche pas", intent=Intent.COMPLAINT, retries=5)
    )
    assert escalate is True
    assert "retries" in reason.lower()


def test_retry_limit_escalates_at_configured_threshold():
    agent = EscalationAgent()
    escalate, reason = agent.should_escalate(
        _state("Le meme outil echoue encore", intent=Intent.COMPLAINT, retries=2)
    )
    assert escalate is True
    assert "retries" in reason.lower()


def test_clean_subscription_request_does_not_escalate():
    agent = EscalationAgent()
    escalate, _ = agent.should_escalate(
        _state(
            "Quel est le statut de mon abonnement ?",
            intent=Intent.SUBSCRIPTION_INFO,
            confidence=0.95,
        )
    )
    assert escalate is False


def test_unknown_with_long_utterance_escalates():
    agent = EscalationAgent()
    long_text = "Je voudrais savoir si vous pouvez m'aider avec quelque chose de très spécifique"
    escalate, _ = agent.should_escalate(_state(long_text, intent=Intent.UNKNOWN))
    assert escalate is True


def test_unknown_with_short_utterance_does_not_escalate():
    agent = EscalationAgent()
    escalate, _ = agent.should_escalate(_state("hmm", intent=Intent.UNKNOWN))
    assert escalate is False
