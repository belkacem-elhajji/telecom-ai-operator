"""
config/settings.py
-------------------
Centralised, type-safe configuration loaded from environment variables.
All other modules import `settings` from here — never read os.environ directly.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, validated and immutable at runtime."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Groq ---
    offline_demo: bool = True
    live_trial: bool = False

    @property
    def fictional_data(self) -> bool:
        return self.offline_demo or self.live_trial

    groq_api_key: str = Field("", description="Groq API key")
    groq_model_reasoning: str = "openai/gpt-oss-20b"
    groq_model_routing: str = "openai/gpt-oss-20b"

    # --- MySQL ---
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "telecom_app"
    mysql_password: str = ""
    mysql_database: str = "telecom"

    # --- Voice ---
    voice_provider: str = "local_whisper"
    use_local_whisper: bool = True

    whisper_model: str = "small"
    whisper_language: str = "auto"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # --- OpenAI Realtime voice path ---
    openai_api_key: str = ""
    openai_realtime_model: str = "gpt-realtime-mini"
    openai_realtime_voice: str = "marin"
    openai_realtime_language: str = "auto"
    openai_realtime_reasoning_effort: str = "low"

    # --- TTS: Piper (offline fallback) ---
    piper_voice_path: str = "models/piper/fr_FR-siwis-medium.onnx"
    piper_config_path: str = "models/piper/fr_FR-siwis-medium.onnx.json"

    # --- TTS: edge-tts (primary, Microsoft neural voices) ---
    edge_tts_voice: str = "fr-FR-DeniseNeural"   # female, warm, professional
    edge_tts_rate: str = "+0%"                   # speech rate: -50% to +200%
    edge_tts_pitch: str = "+0Hz"                 # pitch: -50Hz to +50Hz

    # --- Artifacts ---
    artifacts_dir: str = "./artifacts"

    # --- UI ---
    gradio_server_name: str = "127.0.0.1"
    gradio_server_port: int = 7860
    gradio_share: bool = False

    # --- Logging ---
    log_level: str = "INFO"

    # --- Escalation ---
    max_tool_retries: int = 2
    frustration_keywords: str = (
        "énervé,colère,inadmissible,scandale,nul,humain,opérateur,manager"
    )

    # ---------- Derived properties ----------
    @computed_field  # type: ignore[misc]
    @property
    def sqlalchemy_url(self) -> str:
        """SQLAlchemy connection URL for MySQL via PyMySQL."""
        if self.fictional_data:
            return f"sqlite:///{self.artifacts_path.as_posix()}/demo.sqlite3"
        from urllib.parse import quote
        pwd = f":{quote(self.mysql_password, safe='')}" if self.mysql_password else ""
        return (
            f"mysql+pymysql://{self.mysql_user}{pwd}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            f"?charset=utf8mb4"
        )

    @computed_field  # type: ignore[misc]
    @property
    def artifacts_path(self) -> Path:
        p = Path(self.artifacts_dir).resolve()
        if self.offline_demo:
            p = p / "demo"
        elif self.live_trial:
            p = p / "live-trial"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @computed_field  # type: ignore[misc]
    @property
    def frustration_keyword_list(self) -> List[str]:
        return [k.strip().lower() for k in self.frustration_keywords.split(",") if k.strip()]

    @computed_field  # type: ignore[misc]
    @property
    def is_openai_realtime_voice(self) -> bool:
        return not self.offline_demo and self.voice_provider.strip().lower() == "openai_realtime"

    @computed_field  # type: ignore[misc]
    @property
    def is_local_whisper_voice(self) -> bool:
        return self.offline_demo or (self.voice_provider.strip().lower() == "local_whisper" and self.use_local_whisper)


# Singleton instance — imported everywhere
settings = Settings()  # type: ignore[call-arg]
