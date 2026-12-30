"""
api/routers/handoffs.py
------------------------
GET /api/handoffs — list pending human handoffs (the call center "queue").
"""
from __future__ import annotations

from fastapi import APIRouter

from api.schemas import HandoffItem, HandoffListResponse
from src.tools import get_handoff_queue

router = APIRouter(prefix="/api/handoffs", tags=["handoffs"])


@router.get("", response_model=HandoffListResponse)
async def list_handoffs() -> HandoffListResponse:
    items = get_handoff_queue()
    return HandoffListResponse(
        queue=[HandoffItem(**item) for item in items],
        total=len(items),
    )
