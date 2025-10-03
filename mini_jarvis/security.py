"""Security helpers for API and web authentication."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status

from mini_jarvis.config import get_settings

SESSION_COOKIE_NAME = "pk_session"
SESSION_TTL_MINUTES = 60 * 8  # 8 hours


def verify_bearer_token(token: str) -> None:
    settings = get_settings()
    expected = settings.api_bearer_token
    if not hmac.compare_digest(expected.encode(), token.encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token")


def _sign(payload: str, secret: str) -> str:
    digest = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode()


def create_session_cookie(subject: str, ttl_minutes: int = SESSION_TTL_MINUTES) -> str:
    settings = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
    nonce = secrets.token_hex(8)
    body = f"{subject}|{int(exp.timestamp())}|{nonce}"
    signature = _sign(body, settings.session_secret)
    token = f"{body}|{signature}"
    return base64.urlsafe_b64encode(token.encode()).decode()


def validate_session_cookie(cookie_value: str) -> Optional[str]:
    settings = get_settings()
    try:
        decoded = base64.urlsafe_b64decode(cookie_value.encode()).decode()
    except Exception:  # noqa: broad-except - invalid cookie should be ignored
        return None

    try:
        subject, exp_ts, nonce, signature = decoded.split("|")
    except ValueError:
        return None

    expected_sig = _sign(f"{subject}|{exp_ts}|{nonce}", settings.session_secret)
    if not hmac.compare_digest(expected_sig, signature):
        return None

    if datetime.now(timezone.utc).timestamp() > float(exp_ts):
        return None

    return subject
