"""
tests/test_handoff_queue.py
---------------------------
Tests for human handoff queue behavior.
"""
from __future__ import annotations

from src.schemas.tools import HandoffInput
from src.tools import handoff_tools


def test_handoff_queue_survives_call_log_persistence_failure(monkeypatch):
    handoff_tools._HANDOFF_QUEUE.clear()

    def fail_upsert(**_kwargs):
        raise RuntimeError("db unavailable")

    monkeypatch.setattr(handoff_tools.CallLogRepository, "upsert", fail_upsert)

    result = handoff_tools.handoff_to_human(
        HandoffInput(
            call_id="call-1",
            customer_id=123,
            reason="Customer requested a human.",
            summary="Customer asked for a human operator.",
            transcript="Je veux parler a un humain.",
        )
    )

    assert result.queued is True
    assert len(handoff_tools.get_handoff_queue()) == 1
    assert handoff_tools.get_handoff_queue()[0]["call_id"] == "call-1"


def test_handoff_queue_deduplicates_by_call_id(monkeypatch):
    handoff_tools._HANDOFF_QUEUE.clear()
    monkeypatch.setattr(handoff_tools.CallLogRepository, "upsert", lambda **_kwargs: None)

    first = handoff_tools.handoff_to_human(
        HandoffInput(
            call_id="call-2",
            customer_id=None,
            reason="Unclear request.",
            summary="Initial summary.",
            transcript="Message initial.",
        )
    )
    second = handoff_tools.handoff_to_human(
        HandoffInput(
            call_id="call-2",
            customer_id=456,
            reason="Repeated failure.",
            summary="Updated summary.",
            transcript="Second message.",
        )
    )

    queue = handoff_tools.get_handoff_queue()
    assert first.handoff_id == second.handoff_id
    assert len(queue) == 1
    assert queue[0]["customer_id"] == 456
    assert queue[0]["reason"] == "Repeated failure."
