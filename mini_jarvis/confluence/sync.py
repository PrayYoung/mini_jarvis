"""Confluence synchronisation logic that feeds the vector store."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from mini_jarvis.config import Settings, get_settings
from mini_jarvis.confluence.client import ConfluenceClient, ConfluencePage
from mini_jarvis.confluence.html_to_text import html_to_chunks
from mini_jarvis.logging_setup import configure_logging
from mini_jarvis.llm.gemini_answer import RAGPipeline
from mini_jarvis.vector.bm25_store import BM25Store
from mini_jarvis.vector.qdrant_store import QdrantVectorStore

logger = logging.getLogger(__name__)


class SyncService:
    def __init__(
        self,
        settings: Settings | None = None,
        client: ConfluenceClient | None = None,
        pipeline: RAGPipeline | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        configure_logging(self.settings.log_level)
        self.client = client or ConfluenceClient(self.settings)
        if pipeline is None:
            vector_store = QdrantVectorStore(self.settings)
            bm25_store = BM25Store()
            self.pipeline = RAGPipeline(vector_store=vector_store, bm25_store=bm25_store, settings=self.settings)
        else:
            self.pipeline = pipeline
        self.state_path = self.settings.data_dir / "sync-state.json"

    def run_once(self) -> None:
        last_synced = self._last_synced_at()
        logger.info("sync.start", last_synced=last_synced.isoformat() if last_synced else None)
        processed = 0
        newest_timestamp: Optional[datetime] = last_synced

        for page in self.client.stream_pages(modified_since=last_synced):
            chunks = html_to_chunks(page.html)
            if not chunks:
                continue
            self._upsert_page(page, chunks)
            processed += 1
            if not newest_timestamp or page.updated_at > newest_timestamp:
                newest_timestamp = page.updated_at
            logger.info(
                "sync.page_processed",
                page_id=page.page_id,
                title=page.title,
                chunk_count=len(chunks),
                updated_at=page.updated_at.isoformat(),
            )

        if newest_timestamp:
            self._write_state(newest_timestamp)
        logger.info("sync.complete", processed=processed, last_synced=newest_timestamp.isoformat() if newest_timestamp else None)

    def _upsert_page(self, page: ConfluencePage, chunks):
        iso_updated = page.updated_at.isoformat()
        self.pipeline.upsert_page(
            space=page.space,
            page_id=page.page_id,
            title=page.title,
            url=page.url,
            labels=page.labels,
            updated_at=iso_updated,
            chunks=chunks,
        )

    def _last_synced_at(self) -> Optional[datetime]:
        if not self.state_path.exists():
            return None
        data = json.loads(self.state_path.read_text(encoding="utf-8"))
        ts = data.get("last_synced")
        if not ts:
            return None
        return datetime.fromisoformat(ts)

    def _write_state(self, timestamp: datetime) -> None:
        payload = {"last_synced": timestamp.isoformat()}
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a Confluence sync once.")
    parser.add_argument("--run-once", action="store_true", help="Execute a single sync iteration and exit")
    args = parser.parse_args()

    service = SyncService()
    service.run_once()
    if not args.run_once:
        logger.info("Sync service run once by default. Use scheduler for continuous runs.")


if __name__ == "__main__":
    main()
