"""
src/agents/tool_agent.py
-------------------------
Selects the next MCP tool to invoke based on intent + entities + state.

We mix a deterministic policy with an LLM fallback. The policy handles the
common, well-understood transitions cheaply and reliably; the LLM is only
asked when the policy can't decide.
"""
from __future__ import annotations

import json
from typing import Optional

from src.agents.base import Agent
from src.schemas import CallState, ToolCall
from src.schemas.intent import Intent
from config import settings
from src.utils import llm, prompts


class ToolAgent(Agent):
    name = "tool_agent"

    # ------------------------------------------------------------------
    def run(self, state: CallState) -> CallState:
        self._emit(state, "🛠️  Selecting next tool…")

        # No model-selected writes or invented identifiers when required fields are missing.
        tool_call = self._policy_choice(state)
        if tool_call is None and state.intent not in {
            Intent.CUSTOMER_LOOKUP.value, Intent.APPOINTMENT_BOOK.value, Intent.APPOINTMENT_CHECK.value,
            Intent.COMPLAINT.value, Intent.SUBSCRIPTION_INFO.value,
        }:
            tool_call = self._llm_choice(state)

        if tool_call is None or tool_call.tool_name == "none":
            self._emit(state, "↪️  No tool needed at this step")
            return state

        state.tool_calls.append(tool_call.model_dump())
        self._emit(
            state,
            f"📌 Tool selected: {tool_call.tool_name}",
            arguments=tool_call.arguments,
        )
        return state

    # ------------------------------------------------------------------
    # Deterministic policy (fast path)
    # ------------------------------------------------------------------
    def _policy_choice(self, state: CallState) -> Optional[ToolCall]:
        intent = state.intent
        ents = state.entities
        customer_id = state.customer.customer_id

        if intent in (Intent.GREETING.value, Intent.GOODBYE.value, Intent.UNKNOWN.value):
            return ToolCall(tool_name="none", arguments={})

        if intent == Intent.HUMAN_REQUEST.value:
            return ToolCall(tool_name="none", arguments={})

        if intent == Intent.FAQ.value:
            return ToolCall(tool_name="retrieve_faq", arguments={"query": state.transcript, "top_k": 3})

        # Identification first
        if customer_id is None:
            if ents.get("customer_id"):
                return ToolCall(
                    tool_name="lookup_customer",
                    arguments={"customer_id": int(ents["customer_id"])},
                )
            if ents.get("phone_number"):
                return ToolCall(
                    tool_name="lookup_customer",
                    arguments={"phone_number": ents["phone_number"]},
                )
            # No way to identify yet — bail to LLM (it may ask for a phone)
            return None

        if intent == Intent.SUBSCRIPTION_INFO.value:
            return ToolCall(
                tool_name="get_subscription_status",
                arguments={"customer_id": customer_id},
            )

        if intent == Intent.COMPLAINT.value:
            return ToolCall(
                tool_name="create_ticket",
                arguments={
                    "customer_id": customer_id,
                    "category": ents.get("complaint_category") or "general",
                    "description": ents.get("complaint_description") or state.transcript,
                    "priority": "high" if "urgent" in state.transcript.lower() else "normal",
                },
            )

        if intent == Intent.APPOINTMENT_CHECK.value:
            return ToolCall(tool_name="check_appointment", arguments={"customer_id": customer_id})

        if intent == Intent.APPOINTMENT_BOOK.value and ents.get("appointment_datetime"):
            return ToolCall(
                tool_name="create_appointment",
                arguments={
                    "customer_id": customer_id,
                    "slot_datetime": ents["appointment_datetime"],
                    "purpose": ents.get("appointment_purpose") or "general",
                },
            )

        return None

    # ------------------------------------------------------------------
    # LLM fallback
    # ------------------------------------------------------------------
    def _llm_choice(self, state: CallState) -> Optional[ToolCall]:
        if settings.offline_demo:
            return None
        catalog = self.mcp.list_tools()
        messages = [
            {"role": "system", "content": prompts.TOOL_AGENT_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Tool catalog:\n{json.dumps(catalog, ensure_ascii=False, indent=2)}\n\n"
                    f"Current state:\n"
                    f"- transcript: {state.transcript}\n"
                    f"- intent: {state.intent}\n"
                    f"- entities: {state.entities}\n"
                    f"- customer: {state.customer.model_dump()}\n\n"
                    f"Choose ONE tool. If none is needed, return tool_name='none'."
                ),
            },
        ]
        try:
            tc: ToolCall = llm.chat_structured(messages, ToolCall, temperature=0.0)
            return tc
        except Exception:
            state.provider_failed = True
            return None
