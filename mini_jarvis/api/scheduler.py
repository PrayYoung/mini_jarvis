"""Background scheduler wiring for periodic Confluence sync."""
from __future__ import annotations

import logging
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from mini_jarvis.config import Settings, get_settings
from mini_jarvis.confluence.sync import SyncService

logger = logging.getLogger(__name__)


class SyncScheduler:
    def __init__(self, settings: Settings | None = None, sync_service: SyncService | None = None) -> None:
        self.settings = settings or get_settings()
        self.sync_service = sync_service or SyncService(self.settings)
        self.scheduler = AsyncIOScheduler(timezone=self.settings.timezone)
        self.job = None

    def start(self) -> None:
        if self.job:
            return
        trigger = CronTrigger.from_crontab(self.settings.sync_cron, timezone=self.settings.timezone)
        self.job = self.scheduler.add_job(self.sync_service.run_once, trigger=trigger, id="confluence-sync")
        self.scheduler.start()
        logger.info("scheduler.started", cron=self.settings.sync_cron)

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def trigger_now(self) -> None:
        logger.info("scheduler.manual_trigger")
        self.sync_service.run_once()
