import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import AppSettings, load_settings, redact_secrets


def test_secret_str_masks_repr_and_str() -> None:
    secret_key = "sk-test-super-secret-value-12345"  # noqa: S105
    settings = AppSettings(
        database_url=SecretStr("postgresql+psycopg://user:pass@localhost:5432/db"),
        llm_api_key=SecretStr(secret_key),
    )

    assert secret_key not in repr(settings)
    assert secret_key not in str(settings)
    assert secret_key not in str(settings.llm_api_key)
    assert "user:pass" not in repr(settings)


def test_validation_error_hides_secret_input() -> None:
    raw_secret = "not-a-valid-secret-str-123"  # noqa: S105
    with pytest.raises(ValidationError) as exc_info:
        AppSettings.model_validate({"database_url": 12345, "llm_api_key": raw_secret})

    error_text = str(exc_info.value)
    assert "12345" not in error_text
    assert raw_secret not in error_text


def test_redact_secrets_replaces_raw_and_secret_str() -> None:
    db_secret = SecretStr("pg-secret-password-999")
    api_secret = "api-token-xyz-777"  # noqa: S105
    message = f"Failed connecting with {db_secret.get_secret_value()} and {api_secret}"

    redacted = redact_secrets(message, [db_secret, api_secret, None, ""])

    assert "pg-secret-password-999" not in redacted
    assert api_secret not in redacted
    assert redacted == "Failed connecting with [REDACTED] and [REDACTED]"


def test_load_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/reburn")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1/")
    monkeypatch.setenv("LLM_API_KEY", "sk-env-key-42")
    monkeypatch.setenv("LLM_MODEL", "llama3.2")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "12.5")

    settings = load_settings()

    assert settings.database_url.get_secret_value() == "postgresql+psycopg://u:p@db:5432/reburn"
    assert settings.llm_base_url == "http://localhost:11434/v1"
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "sk-env-key-42"
    assert settings.llm_model == "llama3.2"
    assert settings.llm_timeout_seconds == 12.5
    assert "sk-env-key-42" not in repr(settings)
