# Sync Notes

Mini Jarvis schedules incremental Confluence syncs with APScheduler. The default cron expression `0 5 * * *` runs at 05:00 server time.

## Delta Updates

The sync job tracks the `lastUpdated` timestamp from Confluence and only reprocesses pages that changed since the previous run.

## Manual Refresh

You can trigger `POST /v1/resync` or click the "Resync now" button in the web UI settings page to pull fresh content.
