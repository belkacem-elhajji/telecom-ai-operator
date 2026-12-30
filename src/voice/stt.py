"""
src/voice/stt.py
-----------------
Speech-to-text using faster-whisper.

The first pass uses VAD for speed. If that returns an empty transcript, we retry
once without VAD because short browser recordings can sometimes be classified as
silence even when they contain speech.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional
import warnings

from config import logger, settings


_VOCABULARY = (
    "Maroc, téléphonie, connexion, panne, fibre, contrat, forfait, facture, conseiller, rendez-vous. "
    "المغرب، الانترنت، اشتراك، موعد، خدمة الزبناء، الهاتف."
)


@lru_cache(maxsize=1)
def _load_model():
    """Lazy-load the Whisper model once per process."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="pkg_resources is deprecated as an API.*",
            category=UserWarning,
        )
        from faster_whisper import WhisperModel

    logger.info(
        f"Loading faster-whisper model={settings.whisper_model} "
        f"device={settings.whisper_device} compute={settings.whisper_compute_type}"
    )
    return WhisperModel(
        settings.whisper_model,
        local_files_only=settings.fictional_data,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def transcribe(audio_path: str, language: Optional[str] = None) -> str:
    """Transcribe an audio file and return the concatenated text."""
    path = Path(audio_path) if audio_path else None
    if not path or not path.exists():
        logger.warning(f"STT: audio file not found at {audio_path!r}")
        return ""

    logger.info(f"STT input size={path.stat().st_size} bytes")

    model = _load_model()
    lang = language or settings.whisper_language

    def _run_transcribe(*, vad_filter: bool, no_speech_threshold: float):
        return model.transcribe(
            str(path),
            language=None if lang == "auto" else lang,
            initial_prompt=_VOCABULARY if lang == "auto" else None,
            condition_on_previous_text=False,
            temperature=0.0,
            beam_size=2,
            best_of=1,
            vad_filter=vad_filter,
            vad_parameters={
                "min_silence_duration_ms": 300,
                "speech_pad_ms": 200,
            } if vad_filter else None,
            no_speech_threshold=no_speech_threshold,
            compression_ratio_threshold=2.4,
        )

    try:
        segments, info = _run_transcribe(vad_filter=True, no_speech_threshold=0.6)
    except RuntimeError as exc:
        if "VAD filter requires the onnxruntime package" not in str(exc):
            raise
        logger.warning(
            "STT VAD is unavailable on this machine; retrying without VAD. "
            f"Reason: {exc}"
        )
        segments, info = _run_transcribe(vad_filter=False, no_speech_threshold=0.9)
    text = " ".join(seg.text.strip() for seg in segments).strip()

    if not text:
        logger.warning("STT first pass returned empty text; retrying without VAD")
        segments, info = _run_transcribe(vad_filter=False, no_speech_threshold=0.9)
        text = " ".join(seg.text.strip() for seg in segments).strip()

    logger.info(
        f"STT [{info.language} p={info.language_probability:.2f} "
        f"dur={info.duration:.1f}s]"
    )
    return text
