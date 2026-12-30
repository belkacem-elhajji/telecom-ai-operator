"""
src/schemas/intent.py
----------------------
Intent taxonomy and structured NLU output.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Intent(str, Enum):
    """Closed set of intents the system can handle (Telecom Support)."""

    CUSTOMER_LOOKUP = "customer_lookup"
    SUBSCRIPTION_INFO = "subscription_info"
    COMPLAINT = "complaint"
    APPOINTMENT_BOOK = "appointment_book"
    APPOINTMENT_CHECK = "appointment_check"
    FAQ = "faq"
    HUMAN_REQUEST = "human_request"
    GREETING = "greeting"
    GOODBYE = "goodbye"
    UNKNOWN = "unknown"


class ExtractedEntities(BaseModel):
    """Entities the Intent Agent may extract from a user utterance."""

    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    customer_id: Optional[int] = None
    complaint_category: Optional[str] = None
    complaint_description: Optional[str] = None
    appointment_purpose: Optional[str] = None
    appointment_datetime: Optional[str] = None  # ISO 8601 if present
    plan_name: Optional[str] = None


class IntentResult(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    reasoning: str = ""
