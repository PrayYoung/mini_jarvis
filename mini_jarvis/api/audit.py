"""Audit logging for user queries."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, List

from mini_jarvis.api import models
from mini_jarvis.config import Settings, get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    query_hash TEXT NOT NULL,
    ip TEXT,
    user_agent TEXT,
    citations TEXT NOT NULL
);
"""


class AuditStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.path = Path(self.settings.audit_db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(SCHEMA)
            conn.commit()

    def log(self, query: str, citations: Iterable[models.Citation], ip: str | None, user_agent: str | None) -> None:
        query_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()
        payload = [citation.model_dump(by_alias=True) for citation in citations]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO audit_log (ts, query_hash, ip, user_agent, citations) VALUES (?, ?, ?, ?, ?)",
                (datetime.utcnow().isoformat(), query_hash, ip, user_agent, json.dumps(payload)),
            )
            conn.commit()

    def fetch_recent(self, limit: int = 50) -> List[models.AuditLogEntry]:
        with self._connect() as conn:
            cursor = conn.execute(
                "SELECT ts, query_hash, ip, user_agent, citations FROM audit_log ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            rows = cursor.fetchall()
        entries: List[models.AuditLogEntry] = []
        for ts, query_hash, ip, user_agent, citations_json in rows:
            citations_raw = json.loads(citations_json)
            citations = [models.Citation(**citation) for citation in citations_raw]
            entries.append(
                models.AuditLogEntry(
                    timestamp=datetime.fromisoformat(ts),
                    queryHash=query_hash,
                    topCitations=citations,
                    ip=ip,
                    userAgent=user_agent,
                )
            )
        return entries
