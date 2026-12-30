"""
src/tools/realtime_tools.py
----------------------------
Tools for OpenAI Realtime mode that bridge to the backend multi-agent pipeline.
"""
from __future__ import annotations

import asyncio
from typing import Optional

from config import logger
from src.schemas.tools import ProcessCustomerTurnInput, ProcessCustomerTurnOutput


async def process_customer_turn(payload: ProcessCustomerTurnInput) -> ProcessCustomerTurnOutput:
    """
    Bridge from OpenAI Realtime to the backend multi-agent orchestration.
    
    This tool:
    1. Accepts a customer turn (message/transcript)
    2. Routes it to the existing OrchestrationService
    3. Runs the full multi-agent pipeline (Intent, Tool, Action, Escalation, Reporter)
    4. Returns the final response, artifacts, and metadata
    
    Called by OpenAI Realtime model to process customer requests instead of
    attempting to solve them directly.
    """
    from api.services.orchestration_service import process_realtime_turn
    
    try:
        result_dict = await process_realtime_turn(
            session_id=payload.session_id,
            message=payload.message,
            language=payload.language,
        )
        # Convert dict result to ProcessCustomerTurnOutput
        return ProcessCustomerTurnOutput(**result_dict)
    except Exception as e:
        logger.exception(f"process_customer_turn failed: {e}")
        return ProcessCustomerTurnOutput(
            success=False,
            session_id=payload.session_id or "error",
            call_id="",
            response="Désolé, je rencontre un problème technique. Transfert non confirmé.",
            transcript=payload.message,
            error="Processing failed",
        )
