import base64
import hashlib
import hmac
import json
import time

from pydantic import BaseModel, ConfigDict, Field


class TelegramAuthPayload(BaseModel):
    """Telegram Login Widget callback payload."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    first_name: str = Field(min_length=1, max_length=256)
    last_name: str | None = Field(default=None, max_length=256)
    username: str | None = Field(default=None, max_length=128)
    photo_url: str | None = Field(default=None, max_length=1024)
    auth_date: int = Field(gt=0)
    hash: str = Field(min_length=64, max_length=64)


INITIAL_USER_BALANCE = 20.0


class UserRecord(BaseModel):
    """Authenticated user profile stored in the database."""

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    username: str | None = None
    first_name: str
    last_name: str | None = None
    photo_url: str | None = None
    balance: float = INITIAL_USER_BALANCE


def verify_telegram_auth(
    payload: TelegramAuthPayload,
    bot_token: str,
    *,
    now_ts: int | None = None,
    max_age_seconds: int = 86_400,
) -> bool:
    """Verify Telegram Login Widget HMAC-SHA256 signature and auth_date freshness."""
    if not bot_token:
        return False
    current_ts = int(time.time()) if now_ts is None else now_ts
    if payload.auth_date > current_ts + 60:
        return False
    if current_ts - payload.auth_date > max_age_seconds:
        return False

    fields: dict[str, str] = {
        "auth_date": str(payload.auth_date),
        "first_name": payload.first_name,
        "id": str(payload.id),
    }
    if payload.last_name is not None:
        fields["last_name"] = payload.last_name
    if payload.photo_url is not None:
        fields["photo_url"] = payload.photo_url
    if payload.username is not None:
        fields["username"] = payload.username

    data_check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret_key = hashlib.sha256(bot_token.encode("utf-8")).digest()
    expected_hash = hmac.new(
        secret_key,
        data_check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected_hash, payload.hash.lower())


def create_session_token(
    user_id: int,
    telegram_id: int,
    secret: str,
    *,
    now_ts: int | None = None,
    ttl_seconds: int = 604_800,
) -> str:
    """Create an HMAC-SHA256 signed session token."""
    current_ts = int(time.time()) if now_ts is None else now_ts
    body = json.dumps(
        {"uid": user_id, "tg": telegram_id, "exp": current_ts + ttl_seconds},
        separators=(",", ":"),
    ).encode("utf-8")
    encoded_body = base64.urlsafe_b64encode(body).decode("ascii").rstrip("=")
    sig = hmac.new(
        secret.encode("utf-8"),
        encoded_body.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded_body}.{sig}"


def verify_session_token(
    token: str,
    secret: str,
    *,
    now_ts: int | None = None,
) -> int | None:
    """Verify a signed session token and return the user_id, or None if invalid/expired."""
    if not token or not secret or "." not in token:
        return None
    encoded_body, provided_sig = token.split(".", 1)
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        encoded_body.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, provided_sig.lower()):
        return None

    padded = encoded_body + "=" * (-len(encoded_body) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    uid = payload.get("uid")
    exp = payload.get("exp")
    if not isinstance(uid, int) or isinstance(uid, bool) or not isinstance(exp, int):
        return None
    current_ts = int(time.time()) if now_ts is None else now_ts
    if current_ts > exp:
        return None
    return uid
