import os
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field, SecretStr

DEFAULT_LLM_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_LLM_MODEL = "google/gemini-2.5-flash"
DEFAULT_LLM_TIMEOUT_SECONDS = 30.0
DEFAULT_TOOL_TIMEOUT_SECONDS = 10.0
DEFAULT_APP_VERSION = "0.1.0"
DEFAULT_LANGFUSE_HOST = "https://cloud.langfuse.com"


def _parse_bool_env(raw: str | None, *, default: bool = False) -> bool:
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


class AppSettings(BaseModel):
    """Application settings with masked secrets in repr, logs, and validation errors."""

    model_config = ConfigDict(hide_input_in_errors=True, frozen=True)

    database_url: SecretStr = SecretStr("postgresql+psycopg://")
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_api_key: SecretStr | None = None
    llm_model: str = DEFAULT_LLM_MODEL
    llm_timeout_seconds: float = Field(default=DEFAULT_LLM_TIMEOUT_SECONDS, gt=0.0)
    llm_fallback_base_url: str | None = None
    llm_fallback_api_key: SecretStr | None = None
    llm_fallback_model: str | None = None
    tool_timeout_seconds: float = Field(default=DEFAULT_TOOL_TIMEOUT_SECONDS, gt=0.0)
    telegram_bot_token: SecretStr | None = None
    telegram_bot_username: str | None = None
    auth_secret: SecretStr | None = None
    app_version: str = DEFAULT_APP_VERSION
    trace_content_enabled: bool = False
    trace_file_path: str | None = None
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = DEFAULT_LANGFUSE_HOST


def load_settings() -> AppSettings:
    """Load application settings from environment variables."""
    database_url = os.getenv("DATABASE_URL") or "postgresql+psycopg://"
    llm_base_url = (os.getenv("LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).rstrip("/")
    llm_api_key = os.getenv("LLM_API_KEY") or None
    llm_model = os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL
    raw_timeout = os.getenv("LLM_TIMEOUT_SECONDS")
    llm_timeout_seconds = float(raw_timeout) if raw_timeout else DEFAULT_LLM_TIMEOUT_SECONDS
    llm_fallback_base_url = (os.getenv("LLM_FALLBACK_BASE_URL") or "").rstrip("/") or None
    llm_fallback_api_key = os.getenv("LLM_FALLBACK_API_KEY") or None
    llm_fallback_model = os.getenv("LLM_FALLBACK_MODEL") or None
    raw_tool_timeout = os.getenv("TOOL_TIMEOUT_SECONDS")
    tool_timeout_seconds = float(raw_tool_timeout) if raw_tool_timeout else DEFAULT_TOOL_TIMEOUT_SECONDS
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or None
    telegram_bot_username = (os.getenv("TELEGRAM_BOT_USERNAME") or "").lstrip("@") or None
    auth_secret = os.getenv("AUTH_SECRET") or None
    app_version = os.getenv("APP_VERSION") or DEFAULT_APP_VERSION
    trace_content_enabled = _parse_bool_env(os.getenv("TRACE_CONTENT_ENABLED"), default=False)
    trace_file_path = os.getenv("TRACE_FILE_PATH") or None
    langfuse_public_key = os.getenv("LANGFUSE_PUBLIC_KEY") or None
    langfuse_secret_key = os.getenv("LANGFUSE_SECRET_KEY") or None
    langfuse_host = (
        os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or DEFAULT_LANGFUSE_HOST
    ).rstrip("/")
    return AppSettings(
        database_url=SecretStr(database_url),
        llm_base_url=llm_base_url,
        llm_api_key=SecretStr(llm_api_key) if llm_api_key is not None else None,
        llm_model=llm_model,
        llm_timeout_seconds=llm_timeout_seconds,
        llm_fallback_base_url=llm_fallback_base_url,
        llm_fallback_api_key=SecretStr(llm_fallback_api_key) if llm_fallback_api_key is not None else None,
        llm_fallback_model=llm_fallback_model,
        tool_timeout_seconds=tool_timeout_seconds,
        telegram_bot_token=SecretStr(telegram_bot_token) if telegram_bot_token is not None else None,
        telegram_bot_username=telegram_bot_username,
        auth_secret=SecretStr(auth_secret) if auth_secret is not None else None,
        app_version=app_version,
        trace_content_enabled=trace_content_enabled,
        trace_file_path=trace_file_path,
        langfuse_public_key=SecretStr(langfuse_public_key) if langfuse_public_key is not None else None,
        langfuse_secret_key=SecretStr(langfuse_secret_key) if langfuse_secret_key is not None else None,
        langfuse_host=langfuse_host,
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
