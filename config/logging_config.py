"""
config/logging_config.py
-------------------------
Centralised logging setup using Loguru. Pretty colours in terminal,
structured JSON to per-call log file.
"""
from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from config.settings import settings


def setup_logging() -> None:
    """Configure Loguru sinks. Idempotent — safe to call multiple times."""
    logger.remove()

    # Terminal sink (human-readable, coloured)
    logger.add(
        sys.stderr,
        level=settings.log_level,
        diagnose=False,
        backtrace=False,
        colorize=True,
        format=(
            "<green>{time:HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
    )

    # Aggregate file sink (rotated)
    log_dir = settings.artifacts_path / "_system_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        str(log_dir / "app.log").replace("{", "{{").replace("}", "}}"),
        level=settings.log_level,
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )

    logger.debug("Logging configured (level=%s)" % settings.log_level)


__all__ = ["setup_logging", "logger"]
