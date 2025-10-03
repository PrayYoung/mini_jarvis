"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfluenceAuth(BaseModel):
    auth_type: str = Field("pat", alias="CONFLUENCE_AUTH_TYPE")
    pat: Optional[str] = Field(None, alias="CONFLUENCE_PAT")
    client_id: Optional[str] = Field(None, alias="CONFLUENCE_OAUTH_CLIENT_ID")
    client_secret: Optional[str] = Field(None, alias="CONFLUENCE_OAUTH_CLIENT_SECRET")
    redirect_uri: Optional[str] = Field(None, alias="CONFLUENCE_OAUTH_REDIRECT_URI")

    @property
    def use_oauth(self) -> bool:
        return self.auth_type.lower() == "oauth"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    confluence_base_url: str = Field("", alias="CONFLUENCE_BASE_URL")
    confluence_allowed_spaces: List[str] = Field(default_factory=list, alias="CONFLUENCE_ALLOWED_SPACES")
    confluence_allowed_page_ids: List[str] = Field(default_factory=list, alias="CONFLUENCE_ALLOWED_PAGE_IDS")
    confluence_username: str = Field("", alias="CONFLUENCE_USERNAME")
    confluence_exclude_labels: List[str] = Field(default_factory=list, alias="CONFLUENCE_EXCLUDE_LABELS")
    allow_sensitive: bool = Field(False, alias="ALLOW_SENSITIVE")

    gemini_api_key: str = Field("", alias="GEMINI_API_KEY")
    gemini_embed_model: str = Field("text-embedding-004", alias="GEMINI_EMBED_MODEL")
    gemini_chat_model: str = Field("gemini-1.5-pro", alias="GEMINI_CHAT_MODEL")

    qdrant_host: str = Field("localhost", alias="QDRANT_HOST")
    qdrant_port: int = Field(6333, alias="QDRANT_PORT")
    qdrant_collection: str = Field("pk_chunks", alias="QDRANT_COLLECTION")

    api_host: str = Field("0.0.0.0", alias="API_HOST")
    api_port: int = Field(8080, alias="API_PORT")
    api_bearer_token: str = Field("change-me", alias="API_BEARER_TOKEN")

    session_secret: str = Field("change-me-session", alias="SESSION_SECRET")

    timezone: str = Field("UTC", alias="TIMEZONE")
    sync_cron: str = Field("0 5 * * *", alias="SYNC_CRON")

    log_level: str = Field("INFO", alias="LOG_LEVEL")

    data_dir: Path = Path("data")
    audit_db_path: Path = Path("data/audit-log.db")

    @field_validator("confluence_allowed_spaces", mode="before")
    @classmethod
    def _split_spaces(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(',') if item.strip()]
        return value or []

    @field_validator("confluence_allowed_page_ids", mode="before")
    @classmethod
    def _split_pages(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(',') if item.strip()]
        return value or []

    @field_validator("confluence_exclude_labels", mode="before")
    @classmethod
    def _split_labels(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(',') if item.strip()]
        return value or []

    @field_validator("allow_sensitive", mode="before")
    @classmethod
    def _bool(cls, value):
        if isinstance(value, str):
            return value.lower() in {"1", "true", "yes", "on"}
        return bool(value)

    class Config:
        json_encoders = {Path: lambda p: str(p)}

    @property
    def is_sample_mode(self) -> bool:
        return not self.confluence_allowed_spaces and not self.confluence_base_url

    @property
    def confluence_auth(self) -> ConfluenceAuth:
        return ConfluenceAuth()


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.audit_db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
