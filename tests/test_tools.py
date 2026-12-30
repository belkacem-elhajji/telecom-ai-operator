"""
tests/test_tools.py
--------------------
Unit tests for the tool layer with the repositories mocked. These do NOT
require a live MySQL database — they isolate the tool functions.

Run:
    pytest tests/test_tools.py -v
"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from src.schemas.tools import (
    CreateTicketInput,
    GetSubscriptionInput,
    LookupCustomerInput,
    RetrieveFaqInput,
)
from src.tools.customer_tools import lookup_customer
from src.tools.faq_tools import retrieve_faq
from src.tools.subscription_tools import get_subscription_status
from src.tools.ticket_tools import create_ticket


# =============================================================================
# lookup_customer
# =============================================================================
def test_lookup_customer_by_phone_found():
    fake = {
        "customer_id": 1,
        "full_name": "Client Démo",
        "phone_number": "0600000000",
        "city": "Casablanca",
    }
    with patch("src.tools.customer_tools.CustomerRepository.find_by_phone", return_value=fake):
        out = lookup_customer(LookupCustomerInput(phone_number="0600000000"))
    assert out.found is True
    assert out.full_name == "Client Démo"
    assert out.city == "Casablanca"


def test_lookup_customer_by_id_not_found():
    with patch("src.tools.customer_tools.CustomerRepository.find_by_id", return_value=None):
        out = lookup_customer(LookupCustomerInput(customer_id=9999))
    assert out.found is False
    assert out.customer_id is None


def test_lookup_customer_no_args_returns_not_found():
    out = lookup_customer(LookupCustomerInput())
    assert out.found is False


# =============================================================================
# get_subscription_status
# =============================================================================
def test_get_subscription_status_returns_rows():
    fake_rows = [
        {
            "subscription_id": 1,
            "customer_id": 1,
            "plan_name": "Premium 30Go",
            "monthly_price": 300.0,
            "status": "active",
        }
    ]
    with patch(
        "src.tools.subscription_tools.SubscriptionRepository.get_for_customer",
        return_value=fake_rows,
    ):
        out = get_subscription_status(GetSubscriptionInput(customer_id=1))
    assert out.customer_id == 1
    assert len(out.subscriptions) == 1
    assert out.subscriptions[0].plan_name == "Premium 30Go"
    assert out.subscriptions[0].status == "active"


# =============================================================================
# create_ticket
# =============================================================================
def test_create_ticket_returns_id():
    fake = {
        "ticket_id": 42,
        "customer_id": 1,
        "category": "network_outage",
        "description": "Plus de réseau",
        "status": "open",
        "priority": "high",
        "created_at": "2026-01-01T10:00:00",
    }
    with patch("src.tools.ticket_tools.TicketRepository.create", return_value=fake):
        out = create_ticket(
            CreateTicketInput(
                customer_id=1,
                category="network_outage",
                description="Plus de réseau",
                priority="high",
            )
        )
    assert out.ticket_id == 42
    assert out.status == "open"
    assert out.category == "network_outage"


# =============================================================================
# retrieve_faq
# =============================================================================
def test_retrieve_faq_returns_hits():
    out = retrieve_faq(RetrieveFaqInput(query="roaming international", top_k=2))
    # at least one hit since our seeded FAQ has a roaming entry
    assert len(out.hits) >= 1
    assert any("roaming" in hit.question.lower() for hit in out.hits)


def test_retrieve_faq_empty_query():
    out = retrieve_faq(RetrieveFaqInput(query="", top_k=3))
    assert out.hits == []
