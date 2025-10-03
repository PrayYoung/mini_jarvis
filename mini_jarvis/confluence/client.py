"""Confluence client that fetches pages and normalises payloads."""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Generator, Iterable, List, Optional

import requests
from dateutil import parser as date_parser
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mini_jarvis.config import Settings, get_settings
from mini_jarvis.logging_setup import configure_logging


@dataclass
class ConfluencePage:
    page_id: str
    title: str
    url: str
    labels: List[str]
    updated_at: datetime
    html: str
    space: str


class ConfluenceError(RuntimeError):
    """Raised when the Confluence API returns an unexpected error."""


class ConfluenceClient:
    def __init__(self, settings: Optional[Settings] = None, session: Optional[requests.Session] = None) -> None:
        self.settings = settings or get_settings()
        self.session = session or requests.Session()
        self.base_url = self.settings.confluence_base_url.rstrip("/")

        self._sample_mode = not (self.base_url and self.settings.confluence_username and self.settings.confluence_auth.pat)
        if self._sample_mode:
            configure_logging(self.settings.log_level)

    def stream_pages(self, modified_since: Optional[datetime] = None) -> Generator[ConfluencePage, None, None]:
        if self._sample_mode:
            yield from self._load_sample_pages()
            return

        spaces = [space.strip() for space in self.settings.confluence_allowed_spaces if space.strip()]
        page_ids = [pid.strip() for pid in self.settings.confluence_allowed_page_ids if pid.strip()]

        for space in spaces:
            yield from self._fetch_space_pages(space, modified_since)

        for page_id in page_ids:
            page = self._fetch_page_by_id(page_id)
            if page and (not modified_since or page.updated_at >= modified_since):
                yield page

    def _load_sample_pages(self) -> Iterable[ConfluencePage]:
        pages: List[ConfluencePage] = []
        sample_dir = self.settings.data_dir / "sample"
        for doc in sample_dir.glob("*.md"):
            text = doc.read_text(encoding="utf-8")
            html = "<pre>" + json.dumps(text)[1:-1].replace("\\n", "<br/>") + "</pre>"
            pages.append(
                ConfluencePage(
                    page_id=doc.stem,
                    title=doc.stem.replace("-", " ").title(),
                    url=f"local://sample/{doc.name}",
                    labels=["sample"],
                    updated_at=datetime.fromtimestamp(doc.stat().st_mtime),
                    html=html,
                    space="SAMPLE",
                )
            )
        return pages

    @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(5), retry=retry_if_exception_type(ConfluenceError))
    def _request(self, method: str, path: str, **kwargs: object) -> dict:
        url = f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        headers.update(self._auth_headers())
        response = self.session.request(method, url, headers=headers, timeout=30, **kwargs)
        if response.status_code == 429:
            raise ConfluenceError("Rate limited by Confluence")
        if response.status_code >= 400:
            raise ConfluenceError(f"Confluence error {response.status_code}: {response.text}")
        return response.json()

    def _auth_headers(self) -> dict:
        if self.settings.confluence_auth.use_oauth:
            raise NotImplementedError("OAuth flow should be handled externally and tokens injected.")
        token = self.settings.confluence_auth.pat or ""
        user = self.settings.confluence_username or ""
        credential = f"{user}:{token}".encode("utf-8")
        encoded = base64.b64encode(credential).decode("utf-8")
        return {
            "Authorization": f"Basic {encoded}",
            "Content-Type": "application/json",
        }

    def _fetch_space_pages(self, space_key: str, modified_since: Optional[datetime]) -> Generator[ConfluencePage, None, None]:
        start = 0
        while True:
            params = {
                "type": "page",
                "spaceKey": space_key,
                "limit": 50,
                "start": start,
                "expand": "version,body.storage,metadata.labels",
            }
            payload = self._request("GET", "/rest/api/content", params=params)
            results = payload.get("results", [])
            if not results:
                break

            for page in results:
                updated = _parse_updated(page)
                if modified_since and updated < modified_since:
                    continue
                labels = _extract_labels(page)
                if self._is_label_excluded(labels):
                    continue
                yield ConfluencePage(
                    page_id=str(page.get("id")),
                    title=page.get("title", "Untitled"),
                    url=self._page_url(page),
                    labels=labels,
                    updated_at=updated,
                    html=page.get("body", {}).get("storage", {}).get("value", ""),
                    space=space_key,
                )

            if payload.get("size", 0) + start >= payload.get("totalSize", 0):
                break
            start += payload.get("size", 0)

    def _fetch_page_by_id(self, page_id: str) -> Optional[ConfluencePage]:
        payload = self._request(
            "GET",
            f"/rest/api/content/{page_id}",
            params={"expand": "version,body.storage,metadata.labels,space"},
        )
        labels = _extract_labels(payload)
        if self._is_label_excluded(labels):
            return None
        space = payload.get("space", {}).get("key", "UNKNOWN")
        return ConfluencePage(
            page_id=str(payload.get("id")),
            title=payload.get("title", "Untitled"),
            url=self._page_url(payload),
            labels=labels,
            updated_at=_parse_updated(payload),
            html=payload.get("body", {}).get("storage", {}).get("value", ""),
            space=space,
        )

    def _is_label_excluded(self, labels: List[str]) -> bool:
        lower = {label.lower() for label in labels}
        excluded = {label.lower() for label in self.settings.confluence_exclude_labels}
        return bool(lower.intersection(excluded)) and not self.settings.allow_sensitive

    def _page_url(self, page: dict) -> str:
        base = self.base_url.rstrip("/wiki")
        webui = page.get("_links", {}).get("webui", "")
        return f"{base}{webui}"


def _parse_updated(page: dict) -> datetime:
    version = page.get("version", {})
    when = version.get("when") or page.get("history", {}).get("lastUpdated", {}).get("when")
    if when:
        return date_parser.parse(when)
    return datetime.utcnow()


def _extract_labels(page: dict) -> List[str]:
    labels = page.get("metadata", {}).get("labels", {}).get("results", [])
    return [label.get("name", "") for label in labels if label.get("name")]
