"""
src/mcp_server/client.py
-------------------------
In-process MCP client.

In production this would speak the MCP wire protocol to a remote server.
For the live demo we short-circuit through `registry.invoke()` so that
agents still go through the *exact same* authorization and logging gate
without paying the cost of stdio piping. The interface is identical, so
swapping in the real protocol later is a one-file change.
"""
from __future__ import annotations

from typing import Any, List

from config import logger
from src.mcp_server import registry
from src.schemas.tools import ToolCall, ToolResult


class MCPClient:
    """The single entry point agents use to invoke tools."""

    def __init__(self, agent_name: str):
        self.agent_name = agent_name

    # ------------------------------------------------------------------
    # Catalog
    # ------------------------------------------------------------------
    def list_tools(self) -> List[dict]:
        """Tools this agent is authorized to call (use this in LLM prompts)."""
        return registry.list_tools_for_agent(self.agent_name)

    # ------------------------------------------------------------------
    # Invocation
    # ------------------------------------------------------------------
    def call(self, tool_name: str, arguments: dict) -> ToolResult:
        """Run one tool. Always returns a ToolResult — never raises."""
        try:
            output = registry.invoke(self.agent_name, tool_name, arguments)
            payload: Any = (
                output.model_dump() if hasattr(output, "model_dump") else output
            )
            return ToolResult(tool_name=tool_name, success=True, output=payload)
        except PermissionError as e:
            logger.error(f"MCP auth error: {e}")
            return ToolResult(tool_name=tool_name, success=False, error=str(e))
        except Exception as e:
            logger.exception(f"MCP tool {tool_name} failed")
            return ToolResult(tool_name=tool_name, success=False, error=str(e))

    def call_envelope(self, envelope: ToolCall) -> ToolResult:
        return self.call(envelope.tool_name, envelope.arguments)
