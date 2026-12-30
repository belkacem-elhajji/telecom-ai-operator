"""
src/tools/customer_tools.py
----------------------------
Implementation of customer-related tools (called via MCP).
"""
from __future__ import annotations

from config import logger
from src.db.repositories import CustomerRepository
from src.schemas.tools import LookupCustomerInput, LookupCustomerOutput


def lookup_customer(payload: LookupCustomerInput) -> LookupCustomerOutput:
    """Find a customer by phone or by ID."""
    if payload.customer_id is not None:
        record = CustomerRepository.find_by_id(payload.customer_id)
    elif payload.phone_number:
        record = CustomerRepository.find_by_phone(payload.phone_number)
    else:
        logger.warning("lookup_customer called without phone or customer_id")
        return LookupCustomerOutput(found=False)

    if record is None:
        return LookupCustomerOutput(found=False)
    return LookupCustomerOutput(found=True, **record)
