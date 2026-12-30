"""
src/mcp_server/server.py
-------------------------
FastMCP server that exposes every tool in the registry over the MCP protocol.

This server can be run standalone:
    python -m src.mcp_server.server

But for the live demo it is more common to use the in-process client
(`src/mcp_server/client.py`) which avoids the overhead of stdio piping while
still going through the same auth gate.
"""
from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from config import logger
from src.mcp_server import registry

mcp = FastMCP("telecom-ai-operator")


def _wrap(tool_name: str):
    """Build an MCP-exposed callable that goes through the auth gate.

    The MCP server treats itself as `action_agent` here; cross-agent calls
    coming from the in-process client carry their own caller identity.
    """
    def _handler(**kwargs: Any) -> Any:
        result = registry.invoke("action_agent", tool_name, kwargs)
        return result.model_dump() if hasattr(result, "model_dump") else result

    _handler.__name__ = tool_name
    _handler.__doc__ = registry.get_spec(tool_name).description
    return _handler


# Register every tool with FastMCP
for spec in [registry.get_spec(name) for name in registry.AUTHORIZATION_MATRIX.keys()]:
    mcp.tool(name=spec.name, description=spec.description)(_wrap(spec.name))


if __name__ == "__main__":  # pragma: no cover
    logger.info("Starting FastMCP server (stdio)…")
    mcp.run()
