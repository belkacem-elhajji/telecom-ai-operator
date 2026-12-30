"""
src/tools/handoff_tools.py
---------------------------
Human escalation, artifact logging, and report compilation tools.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from config import logger, settings
from src.artifacts.store import call_dir as safe_call_dir
from src.db.repositories import CallLogRepository
from src.schemas.tools import (
    CompileReportInput,
    CompileReportOutput,
    HandoffInput,
    HandoffOutput,
    LogCallArtifactInput,
    LogCallArtifactOutput,
)


# In-memory handoff queue (would be Redis / a real queue in production).
_HANDOFF_QUEUE: list[dict] = []


def handoff_to_human(payload: HandoffInput) -> HandoffOutput:
    """Queue a call for a human operator with a concise summary."""
    existing = next(
        (item for item in _HANDOFF_QUEUE if item["call_id"] == payload.call_id),
        None,
    )
    if existing is None:
        handoff_id = str(uuid.uuid4())
        item = {
            "handoff_id": handoff_id,
            "call_id": payload.call_id,
            "customer_id": payload.customer_id,
            "reason": payload.reason,
            "summary": payload.summary,
            "transcript": payload.transcript,
            "queued_at": datetime.utcnow().isoformat(),
        }
        _HANDOFF_QUEUE.append(item)
    else:
        handoff_id = existing["handoff_id"]
        existing.update(
            {
                "customer_id": payload.customer_id,
                "reason": payload.reason,
                "summary": payload.summary,
                "transcript": payload.transcript,
            }
        )

    try:
        CallLogRepository.upsert(
            call_id=payload.call_id,
            customer_id=payload.customer_id,
            transcript=payload.transcript,
            outcome="escalated",
            escalated=True,
            summary=payload.summary,
        )
    except Exception:
        logger.exception(
            "Handoff queued but call log persistence failed for %s",
            payload.call_id,
        )

    logger.info("Call %s handed off to human (%s)", payload.call_id, payload.reason)
    return HandoffOutput(handoff_id=handoff_id, queued=True, summary=payload.summary)


def log_call_artifact(payload: LogCallArtifactInput) -> LogCallArtifactOutput:
    """Persist a JSON artifact for the call (full state snapshot)."""
    call_dir = safe_call_dir(payload.call_id)
    call_dir.mkdir(parents=True, exist_ok=True)
    target = call_dir / "state.json"
    with target.open("w", encoding="utf-8") as f:
        json.dump(payload.payload, f, ensure_ascii=False, indent=2, default=str)
    return LogCallArtifactOutput(stored=True, path=str(target))


def compile_report(payload: CompileReportInput) -> CompileReportOutput:
    """Build a human-readable Markdown report for the call."""
    call_dir = safe_call_dir(payload.call_id)
    state_file = call_dir / "state.json"
    if not state_file.exists():
        return CompileReportOutput(
            call_id=payload.call_id,
            report_path="",
            summary="No state found for this call.",
        )

    state = json.loads(state_file.read_text(encoding="utf-8"))
    report_md = _render_report(state)
    report_path = call_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8")

    summary = state.get("handoff_summary") or state.get("response_text") or "Call completed."
    return CompileReportOutput(
        call_id=payload.call_id,
        report_path=str(report_path),
        summary=summary,
    )


def _render_report(state: dict) -> str:
    customer = state.get("customer") or {}
    entities = state.get("entities") or {}
    history = state.get("conversation_history") or []
    lines = [
        f"# Call Report - `{state.get('call_id')}`",
        "",
        f"- **Status**: `{state.get('status')}`",
        f"- **Outcome**: `{state.get('outcome')}`",
        f"- **Escalated**: `{state.get('escalated')}`",
        f"- **Intent**: `{state.get('intent')}` (conf. {state.get('intent_confidence', 0):.2f})",
        "",
        "## Customer",
        f"- Name: {customer.get('full_name', 'unknown')}",
        f"- Phone: {customer.get('phone_number', 'unknown')}",
        f"- City: {customer.get('city', 'unknown')}",
        "",
        "## Latest transcript",
        "```",
        state.get("transcript", ""),
        "```",
        "",
        "## Extracted entities",
        "```json",
        json.dumps(entities, ensure_ascii=False, indent=2),
        "```",
        "",
        "## Conversation history",
    ]
    if history:
        for item in history:
            lines.append(f"- **{item.get('role', 'unknown')}**: {item.get('content', '')}")
    else:
        lines.append("- No conversation history captured.")
    lines += [
        "",
        "## Agent response",
        "```",
        state.get("response_text", ""),
        "```",
        "",
        "## Tool calls",
    ]
    for call in state.get("tool_calls", []):
        lines.append(f"- `{call.get('tool_name')}` args={call.get('arguments')}")
    lines.append("")
    lines.append("## Tool results")
    for res in state.get("tool_results", []):
        lines.append(f"- `{res.get('tool_name')}` success={res.get('success')}")
    lines.append("")
    if state.get("escalated"):
        lines += [
            "## Handoff summary",
            state.get("handoff_summary") or "(no summary)",
            "",
        ]
    return "\n".join(lines)


def get_handoff_queue() -> list[dict]:
    """Read-only accessor used by the UI to show pending human queue."""
    return list(_HANDOFF_QUEUE)
