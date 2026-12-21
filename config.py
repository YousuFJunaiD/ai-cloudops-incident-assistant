"""Read only this project's .env; shell variables take precedence."""

import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import Field, SecretStr, ValidationError, field_validator

from ai.errors import ConfigurationError
from models.incident import NonBlank, StrictModel

PROJECT_ROOT = Path(__file__).resolve().parent
MAX_LOG_CHARACTERS = 20_000
OLLAMA_BASE_URL = "http://127.0.0.1:11434"


class Settings(StrictModel):
    """Existing OpenAI settings, retained for cloud-mode compatibility."""
    api_key: SecretStr
    model: NonBlank = "gpt-5.4-mini"
    timeout_seconds: float = Field(default=60, ge=1, le=120, allow_inf_nan=False)
    max_output_tokens: int = Field(default=3000, ge=512, le=8000)
    max_log_characters: int = Field(default=MAX_LOG_CHARACTERS, ge=1, le=MAX_LOG_CHARACTERS)


class OllamaSettings(StrictModel):
    model: NonBlank = "gemma4:e2b"
    timeout_seconds: float = Field(default=180, ge=1, le=600, allow_inf_nan=False)
    max_output_tokens: int = Field(default=3000, ge=512, le=8000)
    context_length: int = Field(default=16384, ge=8192, le=131072)
    max_log_characters: int = Field(default=MAX_LOG_CHARACTERS, ge=1, le=MAX_LOG_CHARACTERS)

    @field_validator("model")
    @classmethod
    def local_model_only(cls, value: str) -> str:
        if value.casefold().endswith((":cloud", "-cloud")):
            raise ValueError("Cloud model tags are not allowed in local mode")
        return value


def load_ollama_settings(env_file: Path | None = None) -> OllamaSettings:
    """Independent of OpenAI keys and legacy LLM_* settings."""
    values = {**dotenv_values(env_file or PROJECT_ROOT / ".env", interpolate=False), **os.environ}
    try:
        return OllamaSettings(
            model=values.get("OLLAMA_MODEL", "gemma4:e2b"),
            timeout_seconds=values.get("OLLAMA_TIMEOUT_SECONDS", "180"),
            max_output_tokens=values.get("OLLAMA_MAX_OUTPUT_TOKENS", "3000"),
            context_length=values.get("OLLAMA_CONTEXT_LENGTH", "16384"),
            max_log_characters=values.get("MAX_LOG_CHARACTERS", "20000"),
        )
    except ValidationError:
        raise ConfigurationError(
            "Invalid Ollama configuration. Use an installed local model (no cloud tags) "
            "and the limits documented in README.md."
        ) from None


def load_settings(env_file: Path | None = None) -> Settings:
    """Called only for live mode. Demo mode never needs provider configuration."""
    values = {**dotenv_values(env_file or PROJECT_ROOT / ".env", interpolate=False), **os.environ}
    key = (values.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise ConfigurationError("Live analysis requires OPENAI_API_KEY in your local .env or environment.")
    try:
        return Settings(
            api_key=SecretStr(key),
            model=values.get("LLM_MODEL", "gpt-5.4-mini"),
            timeout_seconds=values.get("LLM_TIMEOUT_SECONDS", "60"),
            max_output_tokens=values.get("LLM_MAX_OUTPUT_TOKENS", "3000"),
            max_log_characters=values.get("MAX_LOG_CHARACTERS", "20000"),
        )
    except ValidationError:
        raise ConfigurationError("Invalid live configuration. Check the limits documented in README.md.") from None
