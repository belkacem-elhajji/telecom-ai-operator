"""
src/tools/ticket_tools.py
--------------------------
"""
from __future__ import annotations

from src.db.repositories import TicketRepository
from src.schemas.tools import CreateTicketInput, CreateTicketOutput


def create_ticket(payload: CreateTicketInput) -> CreateTicketOutput:
    """Create a complaint / support ticket."""
    row = TicketRepository.create(
        customer_id=payload.customer_id,
        category=payload.category,
        description=payload.description,
        priority=payload.priority,
    )
    return CreateTicketOutput(**row)
