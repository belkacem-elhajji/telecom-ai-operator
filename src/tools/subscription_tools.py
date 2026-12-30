"""
src/tools/subscription_tools.py
--------------------------------
"""
from __future__ import annotations

from src.db.repositories import SubscriptionRepository
from src.schemas.tools import (
    GetSubscriptionInput,
    GetSubscriptionOutput,
    GetServiceStatusInput,
    GetServiceStatusOutput,
    SubscriptionRow,
)


def get_subscription_status(payload: GetSubscriptionInput) -> GetSubscriptionOutput:
    """Return all subscriptions tied to a customer (plan + price + status)."""
    rows = SubscriptionRepository.get_for_customer(payload.customer_id)
    return GetSubscriptionOutput(
        customer_id=payload.customer_id,
        subscriptions=[SubscriptionRow(**r) for r in rows],
    )


def get_service_status(payload: GetServiceStatusInput) -> GetServiceStatusOutput:
    """
    PFA-compliant alias for get_subscription_status.
    Retrieves order, request, and service status for a customer.
    """
    rows = SubscriptionRepository.get_for_customer(payload.customer_id)
    return GetServiceStatusOutput(
        customer_id=payload.customer_id,
        subscriptions=[SubscriptionRow(**r) for r in rows],
    )

