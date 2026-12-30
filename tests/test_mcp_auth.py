"""
tests/test_mcp_auth.py
-----------------------
Tests for the MCP authorization gate.

Run:
    pytest tests/test_mcp_auth.py -v
"""
from __future__ import annotations

import pytest

from src.mcp_server import MCPClient, registry


def test_authorized_agent_can_list_tools():
    client = MCPClient("action_agent")
    tools = client.list_tools()
    names = {t["name"] for t in tools}
    assert "lookup_customer" in names
    assert "create_ticket" in names
    # action_agent must NOT be allowed to handoff
    assert "handoff_to_human" not in names


def test_escalation_agent_only_sees_handoff():
    client = MCPClient("escalation_agent")
    tools = client.list_tools()
    names = {t["name"] for t in tools}
    assert names == {"handoff_to_human"}


def test_reporter_agent_only_sees_artifact_tools():
    client = MCPClient("reporter_agent")
    names = {t["name"] for t in client.list_tools()}
    assert names == {"log_call_artifact", "compile_report"}


def test_unauthorized_call_is_blocked():
    # Action agent must NOT be allowed to call handoff_to_human
    with pytest.raises(PermissionError):
        registry.invoke(
            "action_agent",
            "handoff_to_human",
            {
                "call_id": "test",
                "reason": "test",
                "summary": "test",
                "transcript": "test",
            },
        )


def test_unknown_tool_raises_keyerror():
    with pytest.raises(KeyError):
        registry.get_spec("nonexistent_tool")


def test_client_returns_failure_envelope_on_auth_error():
    client = MCPClient("tool_agent")
    # tool_agent cannot create tickets
    result = client.call(
        "create_ticket",
        {"customer_id": 1, "category": "general", "description": "test"},
    )
    assert result.success is False
    assert "not authorized" in (result.error or "").lower()
