"""
src/voice/edge_tts_synth.py
----------------------------
High-quality TTS using Microsoft Edge's free neural voices (edge-tts library).

Why edge-tts?
- Free and unlimited (uses Edge's Read Aloud API).
- Excellent French quality — Neural voices (Denise, Eloise, Henri, ...).
- No API key required.
- Handles all accents and Moroccan names properly.

Cost: requires an internet connection.
Latency: ~500ms for a typical 2-sentence reply.
"""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Optional

from config import logger, settings


# Default voices catalog (for documentation / dev reference)
FRENCH_VOICES = {
    "Denise":     "fr-FR-DeniseNeural",        # Female, warm — recommended
    "Eloise":     "fr-FR-EloiseNeural",        # Female, young
    "Vivienne":   "fr-FR-VivienneMultilingualNeural",  # Female, natural
    "Henri":      "fr-FR-HenriNeural",         # Male, professional
    "Remy":       "fr-FR-RemyMultilingualNeural",      # Male, natural
}


def _resolve_voice() -> str:
    """Get the configured voice with safe defaults."""
    voice = getattr(settings, "edge_tts_voice", None) or "fr-FR-DeniseNeural"
    return voice


async def _synthesize_async(text: str, output_path: str) -> bool:
    """Async wrapper around edge-tts.Communicate."""
    try:
        import edge_tts
    except ImportError:
        logger.error("edge-tts not installed. Run: pip install edge-tts")
        return False

    voice = _resolve_voice()
    rate = getattr(settings, "edge_tts_rate", None) or "+0%"
    pitch = getattr(settings, "edge_tts_pitch", None) or "+0Hz"

    try:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
        )
        await communicate.save(output_path)
        return True
    except Exception as e:
        logger.exception(f"edge-tts synthesis failed: {e}")
        return False


def synthesize_edge(text: str, output_path: Optional[str] = None) -> Optional[str]:
    """
    Synthesize speech using Microsoft Edge's neural voices.

    Returns the path to an MP3 file, or None if synthesis failed.
    (We return MP3 instead of WAV because edge-tts produces MP3 natively;
    browsers handle MP3 just fine in HTML audio tags.)
    """
    if not text or not text.strip():
        return None

    target = (
        Path(output_path)
        if output_path
        else Path(tempfile.mktemp(suffix=".mp3"))
    )

    logger.info(f"🎙️  Edge-TTS [{_resolve_voice()}] → {target}")

    # edge-tts is async-only, so we wrap it in a fresh event loop.
    # (We can't use asyncio.run inside an already-running loop, so we use
    # a dedicated loop per call. Fine for short syntheses.)
    try:
        loop = asyncio.new_event_loop()
        try:
            ok = loop.run_until_complete(_synthesize_async(text, str(target)))
        finally:
            loop.close()
    except Exception as e:
        logger.exception(f"edge-tts loop failed: {e}")
        return None

    if not ok or not target.exists() or target.stat().st_size == 0:
        logger.warning("edge-tts produced no audio")
        return None
    return str(target)


def is_available() -> bool:
    """Cheap check — is the library installed?"""
    try:
        import edge_tts  # noqa
        return True
    except ImportError:
        return False
