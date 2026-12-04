"""TokenShield FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.gateway.proxy import router as gateway_router
from app.saas.database import get_db_manager
from app.saas.routes_analytics import router as analytics_router
from app.saas.routes_projects import router as projects_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize shared async clients (HTTP, Redis) and dispose cleanly on shutdown."""
    settings = get_settings()
    app.state.http_client = httpx.AsyncClient(timeout=settings.provider_timeout_seconds)
    app.state.redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
    yield
    await app.state.http_client.aclose()
    await app.state.redis_client.aclose()
    await get_db_manager().dispose()


def create_app() -> FastAPI:
    """FastAPI application factory."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="High-Concurrency LLM API Gateway with Intent-Verified Semantic Caching, "
        "Loop Detection, and Cost-Anomaly Circuit Breaking.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(gateway_router)
    application.include_router(projects_router)
    application.include_router(analytics_router)

    @application.get("/health", tags=["Health"])
    async def health_check() -> JSONResponse:
        """Verify PostgreSQL and Redis connectivity."""
        db_ok, db_detail = await get_db_manager().check_health()

        redis_ok = False
        redis_detail = "uninitialized"
        redis_client = getattr(application.state, "redis_client", None)
        if redis_client is not None:
            try:
                pong = await redis_client.ping()
                redis_ok = bool(pong)
                redis_detail = "ok" if redis_ok else "ping returned false"
            except Exception as exc:
                logger.warning("Redis healthcheck failed: %s", exc)
                redis_detail = str(exc)

        overall_ok = db_ok and redis_ok
        http_status = status.HTTP_200_OK if overall_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(
            status_code=http_status,
            content={
                "status": "ok" if overall_ok else "degraded",
                "service": settings.app_name,
                "checks": {
                    "postgres": {"healthy": db_ok, "detail": db_detail},
                    "redis": {"healthy": redis_ok, "detail": redis_detail},
                },
            },
        )

    return application


app = create_app()
