"""
src/utils/llm_client.py
------------------------
Thin, robust wrapper around the Groq SDK with retry + JSON-mode helpers.
"""
from __future__ import annotations

import json
from threading import Lock
from typing import List, Optional, Type, TypeVar

from groq import Groq, APIConnectionError
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config import logger, settings

T = TypeVar("T", bound=BaseModel)


class GroqClient:
    """Lightweight Groq client used by all agents."""

    def __init__(self) -> None:
        self._budget_lock = Lock()
        self._remaining = 24
        self._client = (Groq(api_key=settings.groq_api_key, timeout=10, max_retries=0)
                        if not settings.offline_demo and settings.groq_api_key.strip() else None)

    # ------------------------------------------------------------------
    # Plain chat
    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(APIConnectionError),
        reraise=True,
    )
    def chat(
        self,
        messages: List[dict],
        *,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> str:
        if settings.offline_demo or self._client is None:
            raise RuntimeError("Language provider disabled or unconfigured")
        if settings.live_trial:
            with self._budget_lock:
                if self._remaining <= 0:
                    raise RuntimeError("Live trial request limit reached")
                self._remaining -= 1
            max_tokens = min(max_tokens, 320)
        kwargs = dict(
            model=model or settings.groq_model_reasoning,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if kwargs["model"].startswith("openai/gpt-oss-"):
            kwargs["extra_body"] = {"reasoning_effort": "low"}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self._client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content or ""

    # ------------------------------------------------------------------
    # Structured output (Pydantic)
    # ------------------------------------------------------------------
    def chat_structured(
        self,
        messages: List[dict],
        schema: Type[T],
        *,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        repair_attempts: int = 1,
    ) -> T:
        """Force JSON output and validate it against a Pydantic schema."""
        # Inject the JSON schema as a system hint
        schema_hint = (
            "Respond ONLY with a JSON object matching this schema. "
            "No prose, no markdown.\n\n"
            f"Schema:\n{json.dumps(schema.model_json_schema(), ensure_ascii=False)}"
        )
        augmented: List[dict] = [{"role": "system", "content": schema_hint}, *messages]

        raw = self.chat(
            augmented,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )

        # Validate; if it fails, ask the model to repair its own JSON
        try:
            return schema.model_validate_json(raw)
        except ValidationError as e:
            if repair_attempts <= 0:
                logger.error(f"Structured output validation failed (no repair budget)")
                raise
            logger.warning(f"Structured output invalid; attempting repair.")
            repair_messages = [
                *augmented,
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        "Your previous JSON did not validate against the schema. "
                        f"Validation errors: {e}. "
                        "Return a corrected JSON object only."
                    ),
                },
            ]
            return self.chat_structured(
                repair_messages,
                schema,
                model=model,
                temperature=0.0,
                max_tokens=max_tokens,
                repair_attempts=repair_attempts - 1,
            )


# Singleton
llm = GroqClient()
