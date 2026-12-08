import os
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, SecretStr


class AppSettings(BaseModel):
    """Application settings with masked secrets in repr, logs, and validation errors."""

    model_config = ConfigDict(hide_input_in_errors=True, frozen=True)

    database_url: SecretStr = SecretStr("postgresql+psycopg://")
    llm_api_key: SecretStr | None = None


def load_settings() -> AppSettings:
    """Load application settings from environment variables."""
    database_url = os.getenv("DATABASE_URL") or "postgresql+psycopg://"
    llm_api_key = os.getenv("LLM_API_KEY") or None
    return AppSettings(
        database_url=SecretStr(database_url),
        llm_api_key=SecretStr(llm_api_key) if llm_api_key is not None else None,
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
