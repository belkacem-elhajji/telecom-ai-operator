"""
api/routers/sessions.py
------------------------
GET    /api/sessions             — list sessions
GET    /api/sessions/{id}        — get one session with full history
DELETE /api/sessions/{id}        — delete a session
"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException

from api.schemas import CustomerOut, MessageOut, SessionListItem, SessionOut
from src.orchestration import session_manager

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("", response_model=List[SessionListItem])
async def list_sessions() -> List[SessionListItem]:
    out = []
    for s in session_manager.list_sessions():
        out.append(
            SessionListItem(
                session_id=s.session_id,
                customer_name=s.customer.full_name,
                message_count=len(s.messages),
                escalated=s.escalated,
                last_active=s.last_active.isoformat(),
            )
        )
    return out


@router.get("/{session_id}", response_model=SessionOut)
async def get_session(session_id: str) -> SessionOut:
    s = session_manager.get(session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionOut(
        session_id=s.session_id,
        customer=CustomerOut(**s.customer.model_dump(exclude_none=True)),
        messages=[MessageOut(**m.to_dict()) for m in s.messages],
        call_ids=s.call_ids,
        escalated=s.escalated,
        handoff_summary=s.handoff_summary,
        created_at=s.created_at.isoformat(),
        last_active=s.last_active.isoformat(),
    )


@router.delete("/{session_id}")
async def delete_session(session_id: str) -> dict:
    deleted = session_manager.delete(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True, "session_id": session_id}
