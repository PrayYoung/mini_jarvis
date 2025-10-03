"""Dependency injection helpers for FastAPI routes."""
from __future__ import annotations

from functools import lru_cache
from typing import Generator

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mini_jarvis.api import models
from mini_jarvis.config import Settings, get_settings
from mini_jarvis.llm.gemini_answer import RAGPipeline
from mini_jarvis.security import SESSION_COOKIE_NAME, create_session_cookie, validate_session_cookie, verify_bearer_token

security = HTTPBearer(auto_error=False)


@lru_cache
def get_pipeline() -> RAGPipeline:
    return RAGPipeline()


def get_app_settings() -> Settings:
    return get_settings()


def require_bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> None:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    verify_bearer_token(credentials.credentials)


def require_session(request: Request) -> None:
    cookie_value = request.cookies.get(SESSION_COOKIE_NAME)
    if not cookie_value:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing session cookie")
    subject = validate_session_cookie(cookie_value)
    if not subject:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session cookie")


def create_session(response: Response, token: str) -> dict:
    verify_bearer_token(token)
    cookie = create_session_cookie(subject="ui")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=cookie,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=8 * 60 * 60,
    )
    return {"status": "ok"}


class AuditLogger:
    def __init__(self, settings: Settings | None = None) -> None:
        from mini_jarvis.api.audit import AuditStore

        self.store = AuditStore(settings or get_settings())

    def __call__(self) -> Generator[models.AuditLogEntry, None, None]:
        for entry in self.store.fetch_recent():
            yield entry
