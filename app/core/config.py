from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Document Insights API"
    environment: str = "local"
    log_level: str = "INFO"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "document_insights"
    redis_url: str = "redis://localhost:6379/0"

    active_job_limit: int = Field(default=3, ge=1)
    active_job_ttl_seconds: int = Field(default=3600, ge=60)
    summary_cache_ttl_seconds: int = Field(default=86400, ge=60)
    worker_poll_interval_seconds: float = Field(default=1.0, ge=0.1)
    worker_min_processing_seconds: float = Field(default=10.0, ge=0)
    worker_max_processing_seconds: float = Field(default=30.0, ge=0)
    worker_failure_rate: float = Field(default=0.10, ge=0, le=1)
    worker_concurrency: int = Field(default=2, ge=1)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()

