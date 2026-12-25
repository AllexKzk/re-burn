import hashlib
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import AppSettings, load_settings
from app.users.domain import (
    TelegramAuthPayload,
    UserRecord,
    create_session_token,
    verify_session_token,
    verify_telegram_auth,
)
from app.users.storage import get_user_by_id, upsert_telegram_user

SESSION_COOKIE_NAME = "reburn_session"

router = APIRouter(prefix="/auth", tags=["auth"])


def get_db_engine(request: Request) -> Engine:
    """Resolve the application SQLAlchemy Engine from FastAPI app state."""
    return request.app.state.db_engine  # type: ignore[no-any-return]


def _resolve_session_secret(settings: AppSettings) -> str | None:
    if settings.auth_secret is not None:
        return settings.auth_secret.get_secret_value()
    if settings.telegram_bot_token is not None:
        return hashlib.sha256(
            f"session:{settings.telegram_bot_token.get_secret_value()}".encode()
        ).hexdigest()
    return None


def get_optional_current_user(
    request: Request,
    engine: Annotated[Engine, Depends(get_db_engine)],
) -> UserRecord | None:
    """Return the authenticated UserRecord from cookie or Bearer token, or None."""
    settings = load_settings()
    secret = _resolve_session_secret(settings)
    if secret is None:
        return None
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        return None
    user_id = verify_session_token(token, secret)
    if user_id is None:
        return None
    try:
        return get_user_by_id(engine, user_id)
    except SQLAlchemyError:
        return None


@router.get("/config")
def get_auth_config() -> dict[str, object]:
    """Return public Telegram Login Widget configuration."""
    settings = load_settings()
    enabled = bool(settings.telegram_bot_token is not None and settings.telegram_bot_username)
    return {
        "telegram_enabled": enabled,
        "bot_username": settings.telegram_bot_username,
    }


@router.post("/telegram")
def authenticate_telegram(
    payload: TelegramAuthPayload,
    response: Response,
    engine: Annotated[Engine, Depends(get_db_engine)],
) -> dict[str, object]:
    """Verify Telegram Login Widget payload, upsert user, and issue session cookie."""
    settings = load_settings()
    if settings.telegram_bot_token is None:
        raise HTTPException(status_code=503, detail="Telegram auth is not configured")
    bot_token = settings.telegram_bot_token.get_secret_value()
    if not verify_telegram_auth(payload, bot_token):
        raise HTTPException(status_code=401, detail="Invalid or expired Telegram auth payload")

    secret = _resolve_session_secret(settings)
    if secret is None:
        raise HTTPException(status_code=503, detail="Auth session secret is not configured")

    try:
        user = upsert_telegram_user(engine, payload)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="User storage is unavailable") from exc

    token = create_session_token(user.id, user.telegram_id, secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=604_800,
    )
    return {"user": user.model_dump(), "token": token}


@router.get("/me")
def read_current_user(
    user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
) -> dict[str, object]:
    """Return the currently authenticated user, or 401 if unauthenticated."""
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": user.model_dump()}


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    """Clear the session cookie."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, samesite="lax")
    return {"ok": True}
