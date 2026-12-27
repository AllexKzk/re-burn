import hashlib
import hmac
import time

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from app.main import create_app
from app.users.domain import (
    TelegramAuthPayload,
    create_session_token,
    verify_session_token,
    verify_telegram_auth,
)


def _sign_telegram_payload(
    *,
    bot_token: str,
    telegram_id: int = 123456789,
    first_name: str = "Alex",
    username: str | None = "allexkzk",
    auth_date: int | None = None,
) -> dict[str, object]:
    ts = int(time.time()) if auth_date is None else auth_date
    fields: dict[str, str] = {
        "auth_date": str(ts),
        "first_name": first_name,
        "id": str(telegram_id),
    }
    if username is not None:
        fields["username"] = username
    data_check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hashlib.sha256(bot_token.encode()).digest()
    signature = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    return {
        "id": telegram_id,
        "first_name": first_name,
        "username": username,
        "auth_date": ts,
        "hash": signature,
    }


def test_verify_telegram_auth_accepts_valid_and_rejects_tampered() -> None:
    bot_key = "12345:fixture-bot"
    now = 1_700_000_000
    raw = _sign_telegram_payload(bot_token=bot_key, auth_date=now - 10)
    payload = TelegramAuthPayload.model_validate(raw)
    assert verify_telegram_auth(payload, bot_key, now_ts=now) is True

    tampered = payload.model_copy(update={"first_name": "Mallory"})
    assert verify_telegram_auth(tampered, bot_key, now_ts=now) is False
    assert verify_telegram_auth(payload, bot_key, now_ts=now + 100_000) is False


def test_session_token_roundtrip_and_expiry() -> None:
    signing_key = "fixture-session-key"
    now = 1_700_000_000
    signed = create_session_token(42, 999, signing_key, now_ts=now, ttl_seconds=60)
    assert verify_session_token(signed, signing_key, now_ts=now + 10) == 42
    assert verify_session_token(signed, "wrong-key", now_ts=now + 10) is None
    assert verify_session_token(signed, signing_key, now_ts=now + 61) is None


def test_auth_endpoints_telegram_login_me_and_logout(monkeypatch: MonkeyPatch) -> None:
    bot_key = "99999:fixture-bot"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", bot_key)
    monkeypatch.setenv("TELEGRAM_BOT_USERNAME", "reburn_test_bot")
    monkeypatch.setenv("AUTH_SECRET", "unit-fixture-key")

    app = create_app("sqlite+pysqlite:///:memory:")
    with TestClient(app) as client:
        cfg = client.get("/auth/config")
        assert cfg.status_code == 200
        assert cfg.json() == {"telegram_enabled": True, "bot_username": "reburn_test_bot"}

        unauth = client.get("/auth/me")
        assert unauth.status_code == 401

        wrong_key = "00000:wrong"
        bad_payload = _sign_telegram_payload(bot_token=wrong_key)
        bad_resp = client.post("/auth/telegram", json=bad_payload)
        assert bad_resp.status_code == 401

        good_payload = _sign_telegram_payload(bot_token=bot_key)
        login_resp = client.post("/auth/telegram", json=good_payload)
        assert login_resp.status_code == 200
        body = login_resp.json()
        assert body["user"]["telegram_id"] == 123456789
        assert body["user"]["username"] == "allexkzk"
        assert body["user"]["balance"] == 20.0

        me_resp = client.get("/auth/me")
        assert me_resp.status_code == 200
        assert me_resp.json()["user"]["first_name"] == "Alex"
        assert me_resp.json()["user"]["balance"] == 20.0

        buy_ok = client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 8.0})
        assert buy_ok.status_code == 200
        assert buy_ok.json()["balance"] == 12.0
        assert buy_ok.json()["plots"][0]["owner_user_id"] == body["user"]["id"]

        my_plots = client.get("/cemetery/my-plots")
        assert my_plots.status_code == 200
        assert len(my_plots.json()["plots"]) == 1
        assert my_plots.json()["plots"][0]["x"] == 0

        buy_fail = client.post("/cemetery/plots", json={"x": 1, "y": 0, "price": 15.0})
        assert buy_fail.status_code == 400

        # Cannot buy below current neighbor-inflated plot price
        current_neighbor_price = buy_ok.json()["plots"][1]["price"]
        assert current_neighbor_price > 1.0
        buy_too_cheap = client.post("/cemetery/plots", json={"x": 1, "y": 0, "price": 1.0})
        assert buy_too_cheap.status_code == 400

        logout_resp = client.post("/auth/logout")
        assert logout_resp.status_code == 200
        assert client.get("/auth/me").status_code == 401
