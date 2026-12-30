"""
src/artifacts/store.py
-----------------------
Per-call artifact persistence helpers (read side).

The write side is in `src/tools/handoff_tools.py` (via the MCP `log_call_artifact`
and `compile_report` tools).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from config import settings


def call_dir(call_id: str) -> Path:
    import re
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", call_id):
        raise ValueError("Invalid call ID")
    root = settings.artifacts_path.resolve()
    target = root / call_id
    if target.resolve() != target or target.is_reserved():
        raise ValueError("Invalid call folder")
    return target


def load_state(call_id: str) -> Optional[dict]:
    p = call_dir(call_id) / "state.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def load_report(call_id: str) -> Optional[str]:
    p = call_dir(call_id) / "report.md"
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8")
