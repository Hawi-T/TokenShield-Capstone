"""Application settings loaded from environment variables via Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for TokenShield gateway and all sub-group modules."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "TokenShield"
    app_env: str = "development"
    log_level: str = "INFO"
    backend_port: int = 8000
    cors_origins: list[str] = ["http://localhost:3000"]

    # Database & Cache
    database_url: str = "postgresql+asyncpg://tokenshield:tokenshield_dev_password@localhost:5432/tokenshield"
    redis_url: str = "redis://localhost:6379/0"

    # Upstream Providers
    mock_llm_url: str = "http://localhost:8001"
    primary_provider_url: str = "http://localhost:8001"
    fallback_provider_url: str = "http://localhost:8001"
    provider_timeout_seconds: float = 30.0

    # Security (Sub-Group 4)
    api_key_pepper: str = "dev-only-change-me-pepper-32chars"
    allow_dev_passthrough_auth: bool = True

    # Rate Limiting (Sub-Group 1)
    default_rate_limit_capacity: int = 60
    default_rate_limit_refill_per_sec: float = 1.0

    # Semantic Cache & Intent Verification (Sub-Group 2)
    exact_cache_ttl_seconds: int = 3600
    semantic_similarity_threshold: float = 0.88
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Resilience (Sub-Group 3)
    loop_detection_window: int = 5
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_seconds: int = 30


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
