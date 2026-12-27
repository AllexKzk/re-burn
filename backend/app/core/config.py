import os
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field, SecretStr

DEFAULT_LLM_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_LLM_MODEL = "google/gemini-2.5-flash"
DEFAULT_LLM_TIMEOUT_SECONDS = 30.0


class AppSettings(BaseModel):
    """Application settings with masked secrets in repr, logs, and validation errors."""

    model_config = ConfigDict(hide_input_in_errors=True, frozen=True)

    database_url: SecretStr = SecretStr("postgresql+psycopg://")
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_api_key: SecretStr | None = None
    llm_model: str = DEFAULT_LLM_MODEL
    llm_timeout_seconds: float = Field(default=DEFAULT_LLM_TIMEOUT_SECONDS, gt=0.0)
    telegram_bot_token: SecretStr | None = None
    telegram_bot_username: str | None = None
    auth_secret: SecretStr | None = None


def load_settings() -> AppSettings:
    """Load application settings from environment variables."""
    database_url = os.getenv("DATABASE_URL") or "postgresql+psycopg://"
    llm_base_url = (os.getenv("LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).rstrip("/")
    llm_api_key = os.getenv("LLM_API_KEY") or None
    llm_model = os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL
    raw_timeout = os.getenv("LLM_TIMEOUT_SECONDS")
    llm_timeout_seconds = float(raw_timeout) if raw_timeout else DEFAULT_LLM_TIMEOUT_SECONDS
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or None
    telegram_bot_username = (os.getenv("TELEGRAM_BOT_USERNAME") or "").lstrip("@") or None
    auth_secret = os.getenv("AUTH_SECRET") or None
    return AppSettings(
        database_url=SecretStr(database_url),
        llm_base_url=llm_base_url,
        llm_api_key=SecretStr(llm_api_key) if llm_api_key is not None else None,
        llm_model=llm_model,
        llm_timeout_seconds=llm_timeout_seconds,
        telegram_bot_token=SecretStr(telegram_bot_token) if telegram_bot_token is not None else None,
        telegram_bot_username=telegram_bot_username,
        auth_secret=SecretStr(auth_secret) if auth_secret is not None else None,
    )


def redact_secrets(text: str, secrets: Sequence[str | SecretStr | None]) -> str:
    """Replace any non-empty secret values in text with a fixed mask."""
    masked = text
    for item in secrets:
        if item is None:
            continue
        raw = item.get_secret_value() if isinstance(item, SecretStr) else item
        if raw:
            masked = masked.replace(raw, "[REDACTED]")
    return masked
