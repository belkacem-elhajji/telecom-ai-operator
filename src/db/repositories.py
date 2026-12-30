"""
src/db/repositories.py
-----------------------
Data access layer. All SQL goes through here — tools never talk to the ORM directly.
Keeps business logic out of the agents and makes the data layer easy to mock.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.engine import session_scope
from src.db.models import Appointment, CallLog, Customer, Subscription, Ticket


# =============================================================================
# Helpers
# =============================================================================
def _normalise_phone(phone: str) -> str:
    """Strip spaces, dashes, and country prefix variants for robust matching."""
    digits = re.sub(r"\D", "", phone)
    # Moroccan numbers: tolerate "212XXXXXXXXX" vs "0XXXXXXXXX"
    if digits.startswith("212") and len(digits) >= 12:
        digits = "0" + digits[3:]
    return digits


# =============================================================================
# Customer
# =============================================================================
class CustomerRepository:
    @staticmethod
    def find_by_phone(phone: str) -> Optional[dict]:
        norm = _normalise_phone(phone)
        with session_scope() as s:
            stmt = select(Customer).where(Customer.phone_number == norm)
            customer = s.execute(stmt).scalar_one_or_none()
            if customer is None:
                # Loose fallback (in case stored format differs)
                stmt = select(Customer)
                for c in s.execute(stmt).scalars():
                    if _normalise_phone(c.phone_number) == norm:
                        customer = c
                        break
            if customer is None:
                return None
            return {
                "customer_id": customer.customer_id,
                "full_name": customer.full_name,
                "phone_number": customer.phone_number,
                "city": customer.city,
            }

    @staticmethod
    def find_by_id(customer_id: int) -> Optional[dict]:
        with session_scope() as s:
            customer = s.get(Customer, customer_id)
            if customer is None:
                return None
            return {
                "customer_id": customer.customer_id,
                "full_name": customer.full_name,
                "phone_number": customer.phone_number,
                "city": customer.city,
            }


# =============================================================================
# Subscription
# =============================================================================
class SubscriptionRepository:
    @staticmethod
    def get_for_customer(customer_id: int) -> List[dict]:
        with session_scope() as s:
            stmt = select(Subscription).where(Subscription.customer_id == customer_id)
            rows = s.execute(stmt).scalars().all()
            return [
                {
                    "subscription_id": r.subscription_id,
                    "customer_id": r.customer_id,
                    "plan_name": r.plan_name,
                    "monthly_price": float(r.monthly_price),
                    "status": r.status,
                }
                for r in rows
            ]


# =============================================================================
# Ticket
# =============================================================================
class TicketRepository:
    @staticmethod
    def create(
        customer_id: int,
        category: str,
        description: str,
        priority: str = "normal",
    ) -> dict:
        with session_scope() as s:
            ticket = Ticket(
                customer_id=customer_id,
                category=category,
                description=description,
                priority=priority,
                status="open",
            )
            s.add(ticket)
            s.flush()
            return {
                "ticket_id": ticket.ticket_id,
                "customer_id": ticket.customer_id,
                "category": ticket.category,
                "description": ticket.description,
                "status": ticket.status,
                "priority": ticket.priority,
                "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
            }

    @staticmethod
    def list_for_customer(customer_id: int) -> List[dict]:
        with session_scope() as s:
            stmt = (
                select(Ticket)
                .where(Ticket.customer_id == customer_id)
                .order_by(Ticket.created_at.desc())
            )
            return [
                {
                    "ticket_id": t.ticket_id,
                    "category": t.category,
                    "description": t.description,
                    "status": t.status,
                    "priority": t.priority,
                    "created_at": t.created_at.isoformat() if t.created_at else None,
                }
                for t in s.execute(stmt).scalars()
            ]


# =============================================================================
# Appointment
# =============================================================================
class AppointmentRepository:
    @staticmethod
    def create(customer_id: int, slot: datetime, purpose: str) -> dict:
        with session_scope() as s:
            appt = Appointment(
                customer_id=customer_id,
                slot_datetime=slot,
                purpose=purpose,
                status="scheduled",
            )
            s.add(appt)
            s.flush()
            return {
                "appointment_id": appt.appointment_id,
                "customer_id": appt.customer_id,
                "slot_datetime": appt.slot_datetime.isoformat(),
                "purpose": appt.purpose,
                "status": appt.status,
            }

    @staticmethod
    def find_for_customer(customer_id: int) -> List[dict]:
        with session_scope() as s:
            stmt = (
                select(Appointment)
                .where(Appointment.customer_id == customer_id)
                .order_by(Appointment.slot_datetime.asc())
            )
            return [
                {
                    "appointment_id": a.appointment_id,
                    "slot_datetime": a.slot_datetime.isoformat(),
                    "purpose": a.purpose,
                    "status": a.status,
                }
                for a in s.execute(stmt).scalars()
            ]


# =============================================================================
# Call log
# =============================================================================
class CallLogRepository:
    @staticmethod
    def upsert(
        call_id: str,
        customer_id: Optional[int],
        transcript: str,
        outcome: str,
        escalated: bool,
        summary: Optional[str],
    ) -> None:
        with session_scope() as s:
            existing = s.get(CallLog, call_id)
            if existing is None:
                s.add(
                    CallLog(
                        call_id=call_id,
                        customer_id=customer_id,
                        transcript=transcript,
                        outcome=outcome,
                        escalated=1 if escalated else 0,
                        summary=summary,
                    )
                )
            else:
                existing.customer_id = customer_id
                existing.transcript = transcript
                existing.outcome = outcome
                existing.escalated = 1 if escalated else 0
                existing.summary = summary
