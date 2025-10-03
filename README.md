# mini_jarvis · Personal Knowledge Agent

![mini_jarvis logo](./docs/assets/mini-jarvis-logo.svg)

[![FastAPI](https://img.shields.io/badge/backend-FastAPI-109989?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![Next.js](https://img.shields.io/badge/frontend-Next.js-000000?logo=next.js&logoColor=white)](https://nextjs.org/) [![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE) [![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![Poetry](https://img.shields.io/badge/build-Poetry-60A5FA?logo=poetry&logoColor=white)](https://python-poetry.org/)

Mini Jarvis transforms selected Confluence spaces into a private Retrieval-Augmented Generation (RAG) knowledge base powered by Gemini. It ingests approved pages on a schedule, chunks + embeds the content into Qdrant, and serves cited answers through a harden-by-default FastAPI backend and a Next.js web console.

---

## Table of Contents
- [Architecture](#architecture)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Local Development](#local-development)
- [Running with Docker Compose](#running-with-docker-compose)
- [API Endpoints](#api-endpoints)
- [Web UI Highlights](#web-ui-highlights)
- [Security & Privacy](#security--privacy)
- [Maintenance & Ops](#maintenance--ops)
- [Testing & Quality](#testing--quality)
- [Roadmap Ideas](#roadmap-ideas)
- [Contributing](#contributing)
- [License](#license)

## Architecture

![System architecture](./docs/assets/mini-jarvis-architecture.svg)

1. **Confluence ingest** – OAuth/PAT authentication, space + label allowlists, delta sync.
2. **ETL & storage** – HTML sanitised into heading-aware chunks; Gemini embeddings hashed locally when offline; vectors land in Qdrant, text in BM25.
3. **RAG pipeline** – Hybrid retrieval (vector + keyword), optional re-ranking, sensitive label redaction, Gemini 1.5 answerer with enforced citations.
4. **Experience layer** – FastAPI serves `/v1/ask`, `/v1/resync`, `/v1/settings`, `/v1/audit`; Next.js chat UI consumes the API via HTTP-only sessions.

## Features

- 🔁 Incremental Confluence syncing with APScheduler cron + manual `/v1/resync` trigger.
- 🧠 Hybrid retrieval leveraging Gemini embeddings, Qdrant vector similarity, and optional BM25 keyword search.
- 🛡️ Privacy guardrails: sensitive-label denylist, HTTP-only cookie sessions, bearer-protected API, audit log for every answer.
- 📊 Auditability: structured JSON logs via `structlog`, SQLite audit ledger with CSV export.
- 🧪 Ready-to-run sample mode that indexes `data/sample/*.md` when Confluence credentials are omitted.
- 🚀 One-command local stack (`make up`) running FastAPI, Qdrant, and Next.js behind Docker Compose.

## Technology Stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.11, FastAPI, Pydantic, Uvicorn, APScheduler |
| Integrations | Atlassian REST API, Gemini (google-generativeai), Tenacity |
| Retrieval | Qdrant, `rank-bm25`, deterministic hash embeddings fallback |
| Frontend | Next.js 14 (App Router), TypeScript, React Markdown |
| Tooling | Poetry, Ruff, Black, Mypy, Pytest, Docker Compose |

## Quick Start

### 1. Clone and configure
```bash
cp .env.example .env
# Fill in CONFLUENCE_*, GEMINI_API_KEY, API_BEARER_TOKEN, SESSION_SECRET, etc.
```

### 2. Local stack via Docker Compose
```bash
make up
# API:    http://localhost:8080
# Web UI: http://localhost:3000
```

### 3. Bootstrap the UI session
1. Open `http://localhost:3000/settings`.
2. Enter the bearer token from `.env` in the **Access** form – this issues an HTTP-only cookie.
3. Switch to the chat view and start asking questions.

### 4. Trigger a sync (optional)
```bash
make sync   # wraps POST /v1/resync
```

### 5. Tear down
```bash
make down
```

> **Tip:** Without Confluence/Gemini credentials the app boots in *sample mode* and indexes the Markdown files under `data/sample/`, producing deterministic pseudo-embeddings so the UI/API can be demoed immediately.

## Configuration

`.env.example` documents each setting. Highlights are summarised below:

| Variable | Description |
| --- | --- |
| `CONFLUENCE_BASE_URL` | Base URL including `/wiki`. Leave blank to rely on sample documents. |
| `CONFLUENCE_AUTH_TYPE` | `pat` or `oauth`. PAT uses `CONFLUENCE_USERNAME` + `CONFLUENCE_PAT`. |
| `CONFLUENCE_ALLOWED_SPACES` | Comma-separated list of space keys to ingest. |
| `CONFLUENCE_ALLOWED_PAGE_IDS` | Optional allowlist of explicit page IDs. |
| `CONFLUENCE_EXCLUDE_LABELS` | Labels to skip unless `ALLOW_SENSITIVE=true`. |
| `ALLOW_SENSITIVE` | Set to `true` to include pages with denylisted labels. |
| `GEMINI_API_KEY` | Required for live embeddings/answers; blank falls back to hashed embeddings. |
| `QDRANT_HOST` / `QDRANT_PORT` | Location of the Qdrant vector store. |
| `API_BEARER_TOKEN` | Shared secret for API access and UI session bootstrap. |
| `SESSION_SECRET` | HMAC secret for signing HTTP-only cookies. |
| `SYNC_CRON` | Cron expression for APScheduler (defaults to `0 5 * * *`). |
| `TIMEZONE` | IANA timezone for scheduler execution. |
| `AUDIT_DB_PATH` | SQLite file storing query audit trail (defaults to `data/audit-log.db`). |

## Local Development

```bash
poetry install --sync
poetry run uvicorn mini_jarvis.api.main:app --reload --host 0.0.0.0 --port 8080
```

In another terminal for the frontend:
```bash
cd web
npm install
npm run dev
```

The UI talks to `http://localhost:8080` by default. Override with `NEXT_PUBLIC_API_BASE_URL` if needed.

## Running with Docker Compose

- `make up` – build & start API, Qdrant, and Next.js services.
- `make logs` – follow container logs.
- `make sync` – exec `scripts/sync_now.sh` inside the API container.
- `scripts/init_qdrant.sh` – idempotently provisions the `pk_chunks` collection (run after Qdrant starts or on dimension change).

Volumes:
- `qdrant_data` – persists vector payloads (store on encrypted disks in production).
- `data/` – stores audit DB and sync state.

## API Endpoints

| Method & Path | Description | Auth |
| --- | --- | --- |
| `GET /v1/health` | Basic health probe with uptime seconds. | Public |
| `POST /v1/session` | Exchange bearer token for HTTP-only session cookie (UI). | Bearer token in body |
| `POST /v1/logout` | Clear the session cookie. | Session |
| `POST /v1/ask` | Submit a natural language query. Returns `{answer, citations[], confidence}`. | Bearer token header *or* session cookie |
| `POST /v1/resync` | Trigger immediate Confluence sync. | Bearer token |
| `GET /v1/settings` | View configured spaces, labels, sensitivity. | Session |
| `GET /v1/audit` | Latest audit log entries. | Session |

## Web UI Highlights

- Chat interface with streaming-ready layout (currently buffered response).
- Markdown rendering with numbered citation chips opening the underlying Confluence pages.
- Settings panel for manual sync trigger, visibility into label filters, and CSV audit export.
- Access gate requiring the shared bearer token; credentials never persist in the browser.

## Security & Privacy

- Confluence credentials remain server-side; PAT should be scoped read-only.
- Sensitive labels (e.g., `private`, `finance-sensitive`) are excluded unless explicitly allowed.
- HTTP bearer token required for programmatic access; UI relies on short-lived, signed cookies.
- Gemini prompting enforces citation output and redacts sensitive chunks when `ALLOW_SENSITIVE=false`.
- Audit logging captures timestamp, caller IP, User-Agent hash, and top citations. Export from the UI or read `data/audit-log.db` directly.
- Recommended hardening:
  - Terminate TLS with a reverse proxy (nginx, Caddy) and enforce TLS 1.2+.
  - Run the stack behind Tailscale/WireGuard or restrict ingress via reverse proxy ACLs.
  - Rotate `API_BEARER_TOKEN` & `SESSION_SECRET` regularly (secret manager + env reload).
  - Persist Qdrant volume on encrypted disks and include in your backup/restore drills.

## Maintenance & Ops

| Command | Purpose |
| --- | --- |
| `make lint` | Ruff lint over `mini_jarvis/` and `tests/`. |
| `make format` / `make format-check` | Run Black for auto-formatting / verification. |
| `make mypy` | Static type checks. |
| `make test` | Pytest suite. |
| `make up` / `make down` / `make logs` | Docker Compose orchestration. |
| `scripts/sync_now.sh` | Execute Confluence sync locally (uses `python -m mini_jarvis.confluence.sync --run-once`). |
| `scripts/init_qdrant.sh` | Recreate the Qdrant collection with the configured dimensionality. |

Logs default to structured JSON (see `mini_jarvis/logging_setup.py`). Point your log shipper at container stdout or pipe to a SIEM.

## Testing & Quality

Run the full suite locally:
```bash
make lint format-check mypy test
```

Unit coverage includes:
- HTML chunking overlaps (`tests/test_chunker.py`).
- Sample-mode Confluence ingestion (`tests/test_confluence_parse.py`).
- BM25 indexing/search behaviour (`tests/test_vector.py`).
- RAG pipeline redaction & citation flow (`tests/test_rag_pipeline.py`).

Extend with integration tests by stubbing Confluence/Qdrant using fixtures or dockerised services.

## Roadmap Ideas

- Stream answers from Gemini to the UI using Server-Sent Events.
- OAuth handshakes for Confluence with automatic token refresh.
- Multi-tenant space segmentation and per-user audit trails.
- Optional rerankers (e.g. Cohere Rerank) or semantic caching layer.
- Automated CI (GitHub Actions) for lint/test gates.

## Contributing

1. Fork and clone.
2. Create a feature branch (`git checkout -b feature/my-improvement`).
3. Install dependencies with Poetry + npm.
4. Run linting and tests before submitting (`make lint format-check mypy test`).
5. Open a pull request describing the change, security impact, and testing performed.

Please avoid committing secrets. Use `.env.local` overrides for experiments.

## License

Licensed under the [Apache 2.0](LICENSE) license.

---

Maintained by the Mini Jarvis team. Collaboration, bug reports, and feature requests are always welcome.
