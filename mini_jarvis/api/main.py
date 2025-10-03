"""FastAPI application exposing the mini_jarvis API."""
from __future__ import annotations

import time
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware

from mini_jarvis.api import models
from mini_jarvis.api.audit import AuditStore
from mini_jarvis.api.deps import create_session, get_app_settings, get_pipeline, require_bearer, require_session, security
from mini_jarvis.api.scheduler import SyncScheduler
from mini_jarvis.confluence.sync import SyncService
from mini_jarvis.config import Settings

app = FastAPI(title="Mini Jarvis", version="0.1.0")
app.state.start_time = time.time()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["POST", "GET"],
    allow_headers=["Authorization", "Content-Type"],
)

scheduler: Optional[SyncScheduler] = None


@app.on_event("startup")
async def startup_event() -> None:
    global scheduler
    settings = get_app_settings()
    pipeline = get_pipeline()
    sync_service = SyncService(settings=settings, pipeline=pipeline)
    sync_service.run_once()
    scheduler = SyncScheduler(settings=settings, sync_service=sync_service)
    scheduler.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    if scheduler:
        scheduler.shutdown()


def _verify(request: Request, credentials=Depends(security)) -> None:
    if credentials:
        require_bearer(credentials)
    else:
        require_session(request)


@app.get("/v1/health", response_model=models.HealthResponse)
async def health() -> models.HealthResponse:
    uptime = time.time() - app.state.start_time
    return models.HealthResponse(uptime_seconds=uptime)


@app.post("/v1/session")
async def create_ui_session(response: Response, payload: dict) -> dict:
    token = payload.get("token")
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing token")
    return create_session(response, token)


@app.post("/v1/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(key="pk_session")
    return {"status": "ok"}


@app.post("/v1/ask", response_model=models.AskResponse, dependencies=[Depends(_verify)])
async def ask_question(request: Request, body: models.AskRequest, background: BackgroundTasks, pipeline=Depends(get_pipeline)) -> models.AskResponse:
    result = pipeline.answer(body.query)
    citations = [models.Citation(title=item["title"], url=item["url"], chunkIndex=item["chunkIndex"]) for item in result.citations]
    response = models.AskResponse(answer=result.answer, citations=citations, confidence=result.confidence)

    audit_store = AuditStore()
    client_host = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    background.add_task(audit_store.log, body.query, citations, client_host, user_agent)
    return response


@app.post("/v1/resync", dependencies=[Depends(require_bearer)])
async def trigger_resync() -> dict:
    if not scheduler:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Scheduler unavailable")
    scheduler.trigger_now()
    return {"status": "started"}


@app.get("/v1/settings", response_model=models.SettingsResponse, dependencies=[Depends(require_session)])
async def get_settings_endpoint(settings: Settings = Depends(get_app_settings)) -> models.SettingsResponse:
    return models.SettingsResponse(
        allowedSpaces=settings.confluence_allowed_spaces,
        excludeLabels=settings.confluence_exclude_labels,
        allowSensitive=settings.allow_sensitive,
    )


@app.get("/v1/audit", response_model=list[models.AuditLogEntry], dependencies=[Depends(require_session)])
async def get_audit_log() -> list[models.AuditLogEntry]:
    store = AuditStore()
    return store.fetch_recent()
