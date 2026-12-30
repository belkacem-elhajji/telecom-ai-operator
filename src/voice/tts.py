"""
src/voice/tts.py
-----------------
Text-to-speech using Piper (local, free, offline).

Falls back gracefully if the Piper voice model is not installed yet —
the demo can still run silently (UI shows the text response).
"""
from __future__ import annotations

import hashlib
import re
import wave
import threading
from functools import lru_cache
import shutil
import subprocess
import tempfile
from pathlib import Path
from unicodedata import name as _ucd_name


def unicodedata_name(c: str) -> str:
    """Return the Unicode character name, or '?' if unknown."""
    try:
        return _ucd_name(c)
    except ValueError:
        return "?"
from typing import Optional

from config import logger, settings


_PIPER_AVAILABLE: Optional[bool] = None


def _cache_target(normalized: str, suffix: str) -> Path:
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    cache_dir = settings.artifacts_path / "tts_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / f"{digest}{suffix}"


def _cached_audio(normalized: str) -> Optional[str]:
    for suffix in (".mp3", ".wav"):
        target = _cache_target(normalized, suffix)
        if target.exists() and target.stat().st_size > 0:
            logger.debug("TTS cache hit")
            return str(target)
    return None


def _check_piper() -> bool:
    """Cache whether Piper is usable (binary + voice model present)."""
    global _PIPER_AVAILABLE
    if _PIPER_AVAILABLE is not None:
        return _PIPER_AVAILABLE

    voice_ok = Path(settings.piper_voice_path).is_file() and Path(settings.piper_config_path).is_file()
    bin_ok = shutil.which("piper") is not None
    _PIPER_AVAILABLE = voice_ok and bin_ok
    if not _PIPER_AVAILABLE:
        logger.warning(
            "TTS disabled: "
            f"piper binary {'found' if bin_ok else 'missing'}, "
            f"voice file {'found' if voice_ok else f'missing ({settings.piper_voice_path})'}"
        )
    return _PIPER_AVAILABLE


def synthesize(text: str, output_path: Optional[str] = None, *, local_only: bool = False) -> Optional[str]:
    """
    Synthesize speech.

    Strategy:
      1. Try edge-tts (Microsoft Azure neural voices, free, high quality)
      2. Fall back to Piper if edge-tts is unavailable or fails (e.g. offline)

    Returns the path to an audio file (MP3 for edge-tts, WAV for Piper),
    or None if both backends are unavailable.
    """
    if not text.strip():
        return None

    # Normalise the text (strip emojis, fix numbers, etc.)
    from src.voice.text_normalizer import normalize_for_tts
    normalized = normalize_for_tts(text)
    if not normalized:
        return None

    # ---- DEBUG (re-enable by setting TTS_DEBUG=1 if needed) ----
    import os
    if os.getenv("TTS_DEBUG") == "1":
        accent_chars = [c for c in normalized if not c.isascii()]
        if accent_chars:
            hex_dump = ", ".join(
                f"{c!r}=U+{ord(c):04X}({unicodedata_name(c)})"
                for c in accent_chars[:20]
            )
            logger.info(f"🔤 TTS non-ASCII chars in text: {hex_dump}")


    arabic = bool(re.search(r"[\u0621-\u064a]", text))
    if output_path is None:
        cached = _cached_audio(normalized)
        if cached:
            return cached

    # ============================================================
    # PRIMARY: edge-tts (Microsoft neural voices — high quality FR)
    # ============================================================
    from src.voice.edge_tts_synth import is_available as edge_available
    from src.voice.edge_tts_synth import synthesize_edge

    if not arabic and not local_only and not settings.fictional_data and edge_available():
        edge_output = output_path
        if edge_output is None:
            edge_output = str(_cache_target(normalized, ".mp3"))
        result = synthesize_edge(normalized, edge_output)
        if result is not None:
            return result
        logger.warning("Edge-TTS failed, falling back to Piper")

    # ============================================================
    # FALLBACK: Piper (local, offline)
    # ============================================================
    if arabic:
        voice = Path("models/piper/ar_JO-kareem-medium.onnx")
        if not voice.is_file():
            logger.warning("Arabic Piper model unavailable, returning text only")
            return None
        return _render(text, str(voice), output_path or str(_cache_target(normalized, ".wav")))
    if not _check_piper():
        return None

    piper_output = output_path
    if piper_output is None:
        piper_output = str(_cache_target(normalized, ".wav"))
    if settings.fictional_data and "siwis" in settings.piper_voice_path:
        try:
            return _render(normalized, settings.piper_voice_path, piper_output)
        except ImportError:
            pass
    return _synthesize_piper(normalized, piper_output)


_render_lock = threading.Lock()


@lru_cache(maxsize=2)
def _load_voice(path):
    from piper_tts import PiperVoice
    return PiperVoice.load(path)


def _render(text, model, target):
    # Serialize the phonemizer; publish only a complete WAV to other requests.
    from io import BytesIO
    with _render_lock:
        buffer = BytesIO()
        with wave.open(buffer, "wb") as stream:
            _load_voice(model).synthesize_wav(text, stream)
        Path(target).write_bytes(buffer.getvalue())
    return target


def _synthesize_piper(normalized: str, output_path: Optional[str] = None) -> Optional[str]:
    """Internal: synthesize via local Piper binary."""


    # The UPMC voice ("Jessica") speaks too quickly by default — we slow it
    # down with --length-scale > 1 to make it natural. The other voices
    # (siwis, tom, mls) sound fine at the default 1.0.
    is_upmc = "upmc" in settings.piper_voice_path.lower()
    length_scale = "1.3" if is_upmc else "1.0"

    target = Path(output_path) if output_path else Path(tempfile.mktemp(suffix=".wav"))
    try:
        proc = subprocess.run(
            [
                "piper",
                "--model",
                settings.piper_voice_path,
                "--config",
                settings.piper_config_path,
                "--output_file",
                str(target),
                "--length-scale",
                length_scale,
                "--sentence-silence",
                "0.3",
            ],
            input=normalized.encode("utf-8"),
            capture_output=True,
            timeout=60,
            check=True,
        )
        if proc.returncode != 0:
            logger.error(f"Piper failed: {proc.stderr.decode(errors='ignore')}")
            return None
        return str(target)
    except FileNotFoundError:
        logger.warning("Piper executable not found in PATH.")
        return None
    except subprocess.TimeoutExpired:
        logger.error("Piper synthesis timed out.")
        return None
    except Exception as e:  # pragma: no cover
        logger.exception(f"TTS error: {e}")
        return None


def synthesize_silent_placeholder(duration_s: float = 0.3) -> str:
    """Produce a short silent wav so the UI's audio player has a file to consume."""
    target = Path(tempfile.mktemp(suffix=".wav"))
    framerate = 22050
    nframes = int(framerate * duration_s)
    with wave.open(str(target), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(framerate)
        w.writeframes(b"\x00\x00" * nframes)
    return str(target)
