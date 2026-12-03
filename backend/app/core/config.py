from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    app_name: str = "Intelligent Land Record Digitalization & Validation API"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./data/runtime/landrecords.db"
    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/0"
    celery_result_backend: str = "redis://redis:6379/1"
    runtime_dir: str = "data/runtime"

    jwt_secret_key: str = "dev-local-secret-change-in-production-32chars"
    jwt_algorithm: str = "HS256"

    auto_accept_threshold: float = 0.90
    reject_threshold: float = 0.50

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
