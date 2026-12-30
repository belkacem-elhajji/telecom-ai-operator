"""
src/mcp_server/registry.py
---------------------------
Tool registry + agent authorization matrix.

A central enforcement point: an agent can only invoke a tool if the (agent, tool)
pair is listed in `AUTHORIZATION_MATRIX`. Every invocation is logged.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Set, Type

from pydantic import BaseModel

from config import logger
from src.schemas.tools import (
    CheckAppointmentInput,
    CheckAppointmentOutput,
    CompileReportInput,
    CompileReportOutput,
    CreateAppointmentInput,
    CreateAppointmentOutput,
    CreateTicketInput,
    CreateTicketOutput,
    GetSubscriptionInput,
    GetSubscriptionOutput,
    GetServiceStatusInput,
    GetServiceStatusOutput,
    HandoffInput,
    HandoffOutput,
    LogCallArtifactInput,
    LogCallArtifactOutput,
    LookupCustomerInput,
    LookupCustomerOutput,
    RetrieveFaqInput,
    RetrieveFaqOutput,
)
from src.tools import (
    check_appointment,
    compile_report,
    create_appointment,
    create_ticket,
    get_subscription_status,
    get_service_status,
    handoff_to_human,
    log_call_artifact,
    lookup_customer,
    retrieve_faq,
)


# =============================================================================
# Tool spec
# =============================================================================
@dataclass
class ToolSpec:
    name: str
    description: str
    fn: Callable[[BaseModel], BaseModel]
    input_model: Type[BaseModel]
    output_model: Type[BaseModel]
    authorized_agents: Set[str] = field(default_factory=set)


# =============================================================================
# Authorization matrix
# =============================================================================
# Which agents may call which tools. The Action Agent is the workhorse;
# the Reporter alone may write artifacts; the Escalation agent alone may handoff.
AUTHORIZATION_MATRIX: Dict[str, Set[str]] = {
    "lookup_customer":        {"action_agent", "tool_agent"},
    "get_subscription_status": {"action_agent"},
    "get_service_status":     {"action_agent"},
    "create_ticket":          {"action_agent"},
    "retrieve_faq":           {"action_agent"},
    "create_appointment":     {"action_agent"},
    "check_appointment":      {"action_agent"},
    "handoff_to_human":       {"escalation_agent"},
    "log_call_artifact":      {"reporter_agent"},
    "compile_report":         {"reporter_agent"},
}


# =============================================================================
# Registry
# =============================================================================
_TOOLS: Dict[str, ToolSpec] = {
    "lookup_customer": ToolSpec(
        name="lookup_customer",
        description="Find a customer by phone number or by customer_id.",
        fn=lookup_customer,
        input_model=LookupCustomerInput,
        output_model=LookupCustomerOutput,
        authorized_agents=AUTHORIZATION_MATRIX["lookup_customer"],
    ),
    "get_subscription_status": ToolSpec(
        name="get_subscription_status",
        description="Return all subscriptions tied to a customer (plan, price, status).",
        fn=get_subscription_status,
        input_model=GetSubscriptionInput,
        output_model=GetSubscriptionOutput,
        authorized_agents=AUTHORIZATION_MATRIX["get_subscription_status"],
    ),
    "get_service_status": ToolSpec(
        name="get_service_status",
        description="Retrieve order, request, or service status for a customer (PFA-compliant name for subscription status).",
        fn=get_service_status,
        input_model=GetServiceStatusInput,
        output_model=GetServiceStatusOutput,
        authorized_agents=AUTHORIZATION_MATRIX["get_service_status"],
    ),
    "create_ticket": ToolSpec(
        name="create_ticket",
        description="Create a complaint or support ticket for a customer.",
        fn=create_ticket,
        input_model=CreateTicketInput,
        output_model=CreateTicketOutput,
        authorized_agents=AUTHORIZATION_MATRIX["create_ticket"],
    ),
    "retrieve_faq": ToolSpec(
        name="retrieve_faq",
        description="Search the telecom FAQ for relevant answers.",
        fn=retrieve_faq,
        input_model=RetrieveFaqInput,
        output_model=RetrieveFaqOutput,
        authorized_agents=AUTHORIZATION_MATRIX["retrieve_faq"],
    ),
    "create_appointment": ToolSpec(
        name="create_appointment",
        description="Book an appointment slot for a customer.",
        fn=create_appointment,
        input_model=CreateAppointmentInput,
        output_model=CreateAppointmentOutput,
        authorized_agents=AUTHORIZATION_MATRIX["create_appointment"],
    ),
    "check_appointment": ToolSpec(
        name="check_appointment",
        description="List existing appointments for a customer.",
        fn=check_appointment,
        input_model=CheckAppointmentInput,
        output_model=CheckAppointmentOutput,
        authorized_agents=AUTHORIZATION_MATRIX["check_appointment"],
    ),
    "handoff_to_human": ToolSpec(
        name="handoff_to_human",
        description="Queue the call for a human operator with a structured summary.",
        fn=handoff_to_human,
        input_model=HandoffInput,
        output_model=HandoffOutput,
        authorized_agents=AUTHORIZATION_MATRIX["handoff_to_human"],
    ),
    "log_call_artifact": ToolSpec(
        name="log_call_artifact",
        description="Persist a JSON artifact (full call state) on disk.",
        fn=log_call_artifact,
        input_model=LogCallArtifactInput,
        output_model=LogCallArtifactOutput,
        authorized_agents=AUTHORIZATION_MATRIX["log_call_artifact"],
    ),
    "compile_report": ToolSpec(
        name="compile_report",
        description="Render the final Markdown report for the call.",
        fn=compile_report,
        input_model=CompileReportInput,
        output_model=CompileReportOutput,
        authorized_agents=AUTHORIZATION_MATRIX["compile_report"],
    ),
}


# =============================================================================
# Public API
# =============================================================================
def list_tools() -> List[Dict[str, Any]]:
    """Lightweight tool catalog used by LLMs to decide what to call."""
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "input_schema": spec.input_model.model_json_schema(),
        }
        for spec in _TOOLS.values()
    ]


def list_tools_for_agent(agent: str) -> List[Dict[str, Any]]:
    """Filtered catalog respecting the auth matrix."""
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "input_schema": spec.input_model.model_json_schema(),
        }
        for spec in _TOOLS.values()
        if agent in spec.authorized_agents
    ]


def get_spec(tool_name: str) -> ToolSpec:
    if tool_name not in _TOOLS:
        raise KeyError(f"Unknown tool: {tool_name!r}")
    return _TOOLS[tool_name]


def is_authorized(agent: str, tool_name: str) -> bool:
    spec = _TOOLS.get(tool_name)
    return spec is not None and agent in spec.authorized_agents


def invoke(agent: str, tool_name: str, arguments: dict) -> Any:
    """Authorize → validate → execute → return Pydantic output."""
    spec = get_spec(tool_name)
    if not is_authorized(agent, tool_name):
        msg = f"Agent {agent!r} is not authorized to call {tool_name!r}"
        logger.warning(f"⛔ MCP auth gate: {msg}")
        raise PermissionError(msg)

    try:
        validated = spec.input_model(**arguments)
    except Exception as e:
        logger.error(f"Invalid arguments for {tool_name}")
        raise ValueError(f"Invalid arguments for {tool_name}") from e

    logger.info(f"🛠️  [{agent}] → {tool_name}")
    result = spec.fn(validated)
    logger.debug("Tool finished")
    return result
