"""Pydantic models for FastAPI I/O."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    title: str
    url: str
    chunk_index: int = Field(default=0, alias="chunkIndex")

    model_config = {"populate_by_name": True}


class AskRequest(BaseModel):
    query: str


class AskResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence: float

    model_config = {"populate_by_name": True}


class HealthResponse(BaseModel):
    status: str = "ok"
    uptime_seconds: float


class SettingsResponse(BaseModel):
    allowedSpaces: List[str]
    excludeLabels: List[str]
    allowSensitive: bool


class AuditLogEntry(BaseModel):
    timestamp: datetime
    queryHash: str
    topCitations: List[Citation]
    ip: Optional[str] = None
    userAgent: Optional[str] = None

    model_config = {"json_encoders": {datetime: lambda dt: dt.isoformat()}}
