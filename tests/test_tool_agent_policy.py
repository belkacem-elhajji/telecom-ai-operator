"""
tests/test_tool_agent_policy.py
--------------------------------
Tests for the Tool Agent's deterministic policy.
These do NOT call the LLM — they exercise the fast-path policy directly.

Run:
    pytest tests/test_tool_agent_policy.py -v
"""
from __future__ import annotations

from src.agents.tool_agent import ToolAgent
from src.schemas import CallState, CustomerProfile
from src.schemas.intent import Intent


def _build_state(intent: Intent, **kwargs) -> CallState:
    state = CallState(transcript=kwargs.pop("transcript", "test"))
    state.intent = intent.value
    state.entities = kwargs.pop("entities", {})
    if kwargs.get("customer_id"):
        state.customer = CustomerProfile(
            customer_id=kwargs["customer_id"],
            full_name=kwargs.get("full_name", "Test"),
        )
    return state


def test_greeting_no_tool():
    agent = ToolAgent()
    state = _build_state(Intent.GREETING)
    tc = agent._policy_choice(state)
    assert tc is not None and tc.tool_name == "none"


def test_subscription_info_requires_lookup_first():
    agent = ToolAgent()
    state = _build_state(
        Intent.SUBSCRIPTION_INFO,
        entities={"phone_number": "0600000000"},
    )
    tc = agent._policy_choice(state)
    assert tc is not None
    assert tc.tool_name == "lookup_customer"
    assert tc.arguments["phone_number"] == "0600000000"


def test_subscription_info_after_lookup_calls_get_status():
    agent = ToolAgent()
    state = _build_state(
        Intent.SUBSCRIPTION_INFO,
        customer_id=1,
    )
    tc = agent._policy_choice(state)
    assert tc is not None
    assert tc.tool_name == "get_subscription_status"
    assert tc.arguments["customer_id"] == 1


def test_complaint_creates_ticket():
    agent = ToolAgent()
    state = _build_state(
        Intent.COMPLAINT,
        customer_id=2,
        entities={
            "complaint_category": "network_outage",
            "complaint_description": "Plus de réseau depuis ce matin",
        },
        transcript="Mon internet ne marche plus",
    )
    tc = agent._policy_choice(state)
    assert tc is not None
    assert tc.tool_name == "create_ticket"
    assert tc.arguments["customer_id"] == 2
    assert tc.arguments["category"] == "network_outage"


def test_human_request_no_tool():
    agent = ToolAgent()
    state = _build_state(Intent.HUMAN_REQUEST, customer_id=3)
    tc = agent._policy_choice(state)
    assert tc is not None and tc.tool_name == "none"


def test_faq_retrieves_faq():
    agent = ToolAgent()
    state = _build_state(
        Intent.FAQ,
        customer_id=4,
        transcript="Comment activer le roaming ?",
    )
    tc = agent._policy_choice(state)
    assert tc is not None
    assert tc.tool_name == "retrieve_faq"
    assert "roaming" in tc.arguments["query"].lower()
