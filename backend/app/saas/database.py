"""Async PostgreSQL database engine, session helpers, and telemetry persistence (Sub-Group 5)."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.saas.models import RequestLog
from app.schemas.gateway import ChatCompletionResponse, GatewayContext

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages SQLAlchemy async engine lifecycle and session creation."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def check_health(self) -> tuple[bool, str]:
        """Verify PostgreSQL connectivity via SELECT 1."""
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True, "ok"
        except Exception as exc:
            logger.warning("PostgreSQL healthcheck failed: %s", exc)
            return False, str(exc)

    async def dispose(self) -> None:
        """Close connection pool gracefully on shutdown."""
        await self.engine.dispose()


_default_db_manager: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    """Return lazily initialized singleton DatabaseManager."""
    global _default_db_manager
    if _default_db_manager is None:
        settings = get_settings()
        _default_db_manager = DatabaseManager(settings.database_url)
    return _default_db_manager


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async SQLAlchemy session."""
    manager = get_db_manager()
    async with manager.session_factory() as session:
        yield session


async def log_request_telemetry(
    ctx: GatewayContext,
    response: ChatCompletionResponse,
    status_code: int = 200,
    db_manager: DatabaseManager | None = None,
) -> None:
    """Persist gateway transaction telemetry asynchronously without blocking responses."""
    manager = db_manager or get_db_manager()
    meta = response.tokenshield_meta
    entry = RequestLog(
        project_id=ctx.project_id,
        api_key_id=ctx.api_key_id,
        request_id=ctx.request_id,
        session_id=ctx.session_id,
        model=response.model,
        provider_used=meta.provider_used,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        total_tokens=response.usage.total_tokens,
        cache_hit=meta.cache_hit,
        cache_tier=meta.cache_tier,
        similarity_score=meta.similarity_score,
        latency_ms=meta.latency_ms,
        cost_usd=meta.cost_usd,
        saved_usd=meta.saved_usd,
        blocked_reason=meta.blocked_reason,
        status_code=status_code,
    )
    try:
        async with manager.session_factory() as session:
            session.add(entry)
            await session.commit()
    except Exception as exc:
        # Walking skeleton gracefully degrades if DB schema hasn't been migrated yet.
        logger.debug("Telemetry persistence skipped (%s): %s", ctx.request_id, exc)
