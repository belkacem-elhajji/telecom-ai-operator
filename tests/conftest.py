"""
tests/conftest.py
------------------
Shared pytest fixtures.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure project root is on sys.path so `from src...` works during tests
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Keep test imports independent of provider credentials and the demo database.
import tempfile
_test_dir = tempfile.TemporaryDirectory()
os.environ.update(OFFLINE_DEMO="true", GROQ_API_KEY="", OPENAI_API_KEY="",
                  ARTIFACTS_DIR=_test_dir.name, HF_HUB_OFFLINE="1")


def pytest_sessionfinish(session, exitstatus):
    from config import logger
    from src.db.engine import engine
    engine.dispose()
    logger.remove()
    _test_dir.cleanup()
