"""
src/schemas/tools.py
---------------------
I/O schemas for every MCP tool. These double as the JSON schema the LLM sees
when reasoning about which tool to call.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


# =============================================================================
# lookup_customer
# =============================================================================
class LookupCustomerInput(BaseModel):
    phone_number: Optional[str] = Field(None, description="Customer phone number (Moroccan format accepted)")
    customer_id: Optional[int] = Field(None, description="Internal customer ID")


class LookupCustomerOutput(BaseModel):
    found: bool
    customer_id: Optional[int] = None
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    city: Optional[str] = None


# =============================================================================
# get_subscription_status
# =============================================================================
class GetSubscriptionInput(BaseModel):
    customer_id: int


class SubscriptionRow(BaseModel):
    subscription_id: int
    plan_name: str
    monthly_price: float
    status: str


class GetSubscriptionOutput(BaseModel):
    customer_id: int
    subscriptions: List[SubscriptionRow]


# =============================================================================
# create_ticket
# =============================================================================
class CreateTicketInput(BaseModel):
    customer_id: int
    category: str = Field(description="e.g. 'network_outage', 'billing', 'sim_card', 'general'")
    description: str
    priority: str = Field(default="normal", description="low | normal | high | urgent")


class CreateTicketOutput(BaseModel):
    ticket_id: int
    customer_id: int
    category: str
    status: str
    created_at: Optional[str] = None


# =============================================================================
# retrieve_faq
# =============================================================================
class RetrieveFaqInput(BaseModel):
    query: str
    top_k: int = 3


class FaqHit(BaseModel):
    question: str
    answer: str
    score: float


class RetrieveFaqOutput(BaseModel):
    hits: List[FaqHit]


# =============================================================================
# create_appointment / check_appointment
# =============================================================================
class CreateAppointmentInput(BaseModel):
    customer_id: int
    slot_datetime: datetime
    purpose: str


class CreateAppointmentOutput(BaseModel):
    appointment_id: int
    customer_id: int
    slot_datetime: str
    purpose: str
    status: str


class CheckAppointmentInput(BaseModel):
    customer_id: int


class AppointmentRow(BaseModel):
    appointment_id: int
    slot_datetime: str
    purpose: str
    status: str


class CheckAppointmentOutput(BaseModel):
    customer_id: int
    appointments: List[AppointmentRow]


# =============================================================================
# handoff_to_human
# =============================================================================
class HandoffInput(BaseModel):
    call_id: str
    customer_id: Optional[int] = None
    reason: str
    summary: str
    transcript: str


class HandoffOutput(BaseModel):
    handoff_id: str
    queued: bool
    summary: str


# =============================================================================
# log_call_artifact
# =============================================================================
class LogCallArtifactInput(BaseModel):
    call_id: str
    payload: dict


class LogCallArtifactOutput(BaseModel):
    stored: bool
    path: str


# =============================================================================
# compile_report
# =============================================================================
class CompileReportInput(BaseModel):
    call_id: str


class CompileReportOutput(BaseModel):
    call_id: str
    report_path: str
    summary: str


# =============================================================================
# get_service_status (alias for get_subscription_status, PFA-compliant tool name)
# =============================================================================
class GetServiceStatusInput(BaseModel):
    customer_id: int


class GetServiceStatusOutput(BaseModel):
    customer_id: int
    subscriptions: List[SubscriptionRow]


# =============================================================================
# process_customer_turn (Realtime->Backend bridge)
# =============================================================================
class ProcessCustomerTurnInput(BaseModel):
    session_id: Optional[str] = None
    message: str
    language: str = "fr"
    source: str = "openai_realtime"


class ProcessCustomerTurnOutput(BaseModel):
    success: bool
    session_id: str
    call_id: str
    response: str  # Final spoken response in French
    transcript: str  # Customer message
    intent: Optional[str] = None
    entities: dict = Field(default_factory=dict)
    tool_calls: List[dict] = Field(default_factory=list)
    tool_results: List[dict] = Field(default_factory=list)
    agent_events: List[dict] = Field(default_factory=list)
    escalated: bool = False
    escalation_reason: Optional[str] = None
    handoff_summary: Optional[str] = None
    outcome: str = "resolved"  # resolved | escalated | failed
    error: Optional[str] = None


# =============================================================================
# Generic tool call envelope (used by the Tool/Action agents)
# =============================================================================
class ToolCall(BaseModel):
    tool_name: str
    arguments: dict = Field(default_factory=dict)


class ToolResult(BaseModel):
    tool_name: str
    success: bool
    output: Any = None
    error: Optional[str] = None
