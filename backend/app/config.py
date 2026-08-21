"""애플리케이션 설정. 환경변수(.env) 기반."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 미설정 시 로컬 SQLite 파일로 폴백 (운영은 PostgreSQL 권장)
    database_url: str = ""
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 1440
    default_collector: str = "sample"
    notify_email_from: str = "noreply@example.com"

    @property
    def effective_database_url(self) -> str:
        return self.database_url or "sqlite:///./auction_dev.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
