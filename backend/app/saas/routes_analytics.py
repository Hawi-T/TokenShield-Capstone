"""SaaS Telemetry & Cost-Savings Analytics Routes (Sub-Group 5, FR-SAAS-03)."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.saas.database import get_db_session
from app.saas.models import RequestLog

router = APIRouter(prefix="/api/v1/analytics", tags=["SaaS Analytics"])


class AnalyticsSummaryResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_requests: int
    cache_hits: int
    cache_hit_rate: float
    total_tokens: int
    total_cost_usd: float
    total_saved_usd: float
    avg_latency_ms: float
    blocked_requests: int


class AnalyticsTimeseriesPoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    bucket_start: str
    requests: int
    cache_hits: int
    blocked_requests: int
    total_tokens: int
    cost_usd: float
    saved_usd: float
    avg_latency_ms: float


class BlockedReasonBreakdown(BaseModel):
    model_config = ConfigDict(frozen=True)

    blocked_reason: str
    count: int


class ProviderUsageBreakdown(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider_used: str
    model: str
    requests: int
    total_tokens: int
    cost_usd: float
    saved_usd: float
    avg_latency_ms: float


def _format_bucket_start(ts: datetime, bucket: Literal["hour", "day"]) -> str:
    utc_ts = ts.astimezone(UTC) if ts.tzinfo is not None else ts.replace(tzinfo=UTC)
    if bucket == "day":
        truncated = utc_ts.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        truncated = utc_ts.replace(minute=0, second=0, microsecond=0)
    return truncated.isoformat().replace("+00:00", "Z")


@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    project_id: str | None = Query(default=None),
    hours: int | None = Query(default=None, ge=1, le=2160),
    db: AsyncSession = Depends(get_db_session),
) -> AnalyticsSummaryResponse:
    """Return aggregated gateway usage, cache hit rate, latency, and cost savings."""
    stmt = select(
        func.count(RequestLog.id).label("total_requests"),
        func.coalesce(
            func.sum(case((RequestLog.cache_hit.is_(True), 1), else_=0)),
            0,
        ).label("cache_hits"),
        func.coalesce(func.sum(RequestLog.total_tokens), 0).label("total_tokens"),
        func.coalesce(func.sum(RequestLog.cost_usd), 0.0).label("total_cost_usd"),
        func.coalesce(func.sum(RequestLog.saved_usd), 0.0).label("total_saved_usd"),
        func.coalesce(func.avg(RequestLog.latency_ms), 0.0).label("avg_latency_ms"),
        func.coalesce(
            func.sum(case((RequestLog.blocked_reason.is_not(None), 1), else_=0)),
            0,
        ).label("blocked_requests"),
    )
    if project_id is not None:
        stmt = stmt.where(RequestLog.project_id == project_id)
    if hours is not None:
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        stmt = stmt.where(RequestLog.created_at >= cutoff)

    row = (await db.execute(stmt)).one()
    total_requests = int(row.total_requests or 0)
    cache_hits = int(row.cache_hits or 0)
    cache_hit_rate = (cache_hits / total_requests) if total_requests > 0 else 0.0

    return AnalyticsSummaryResponse(
        total_requests=total_requests,
        cache_hits=cache_hits,
        cache_hit_rate=round(cache_hit_rate, 4),
        total_tokens=int(row.total_tokens or 0),
        total_cost_usd=round(float(row.total_cost_usd or 0.0), 6),
        total_saved_usd=round(float(row.total_saved_usd or 0.0), 6),
        avg_latency_ms=round(float(row.avg_latency_ms or 0.0), 3),
        blocked_requests=int(row.blocked_requests or 0),
    )


@router.get("/timeseries", response_model=list[AnalyticsTimeseriesPoint])
async def get_analytics_timeseries(
    project_id: str | None = Query(default=None),
    bucket: Literal["hour", "day"] = Query(default="hour"),
    hours: int = Query(default=24, ge=1, le=2160),
    db: AsyncSession = Depends(get_db_session),
) -> list[AnalyticsTimeseriesPoint]:
    """Return hourly or daily time-series spend, cache hits, and blocked request metrics."""
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    stmt = (
        select(RequestLog)
        .where(RequestLog.created_at >= cutoff)
        .order_by(RequestLog.created_at.asc())
    )
    if project_id is not None:
        stmt = stmt.where(RequestLog.project_id == project_id)

    logs = (await db.execute(stmt)).scalars().all()
    grouped: dict[str, dict[str, float]] = defaultdict(
        lambda: {
            "requests": 0,
            "cache_hits": 0,
            "blocked_requests": 0,
            "total_tokens": 0,
            "cost_usd": 0.0,
            "saved_usd": 0.0,
            "latency_sum": 0.0,
        }
    )

    for entry in logs:
        key = _format_bucket_start(entry.created_at, bucket)
        agg = grouped[key]
        agg["requests"] += 1
        if entry.cache_hit:
            agg["cache_hits"] += 1
        if entry.blocked_reason is not None:
            agg["blocked_requests"] += 1
        agg["total_tokens"] += int(entry.total_tokens)
        agg["cost_usd"] += float(entry.cost_usd)
        agg["saved_usd"] += float(entry.saved_usd)
        agg["latency_sum"] += float(entry.latency_ms)

    points: list[AnalyticsTimeseriesPoint] = []
    for bucket_start in sorted(grouped.keys()):
        agg = grouped[bucket_start]
        reqs = int(agg["requests"])
        points.append(
            AnalyticsTimeseriesPoint(
                bucket_start=bucket_start,
                requests=reqs,
                cache_hits=int(agg["cache_hits"]),
                blocked_requests=int(agg["blocked_requests"]),
                total_tokens=int(agg["total_tokens"]),
                cost_usd=round(agg["cost_usd"], 6),
                saved_usd=round(agg["saved_usd"], 6),
                avg_latency_ms=round(agg["latency_sum"] / reqs, 3) if reqs > 0 else 0.0,
            )
        )
    return points


@router.get("/blocked", response_model=list[BlockedReasonBreakdown])
async def get_blocked_breakdown(
    project_id: str | None = Query(default=None),
    hours: int | None = Query(default=None, ge=1, le=2160),
    db: AsyncSession = Depends(get_db_session),
) -> list[BlockedReasonBreakdown]:
    """Return request counts grouped by blocked_reason (rate limits, loops, injection, budget)."""
    stmt = (
        select(
            RequestLog.blocked_reason.label("blocked_reason"),
            func.count(RequestLog.id).label("count"),
        )
        .where(RequestLog.blocked_reason.is_not(None))
        .group_by(RequestLog.blocked_reason)
        .order_by(func.count(RequestLog.id).desc())
    )
    if project_id is not None:
        stmt = stmt.where(RequestLog.project_id == project_id)
    if hours is not None:
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        stmt = stmt.where(RequestLog.created_at >= cutoff)

    rows = (await db.execute(stmt)).all()
    return [
        BlockedReasonBreakdown(blocked_reason=str(row.blocked_reason), count=int(row.count))
        for row in rows
    ]


@router.get("/providers", response_model=list[ProviderUsageBreakdown])
async def get_provider_breakdown(
    project_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> list[ProviderUsageBreakdown]:
    """Return aggregated request, token, cost, and savings breakdown by provider and model."""
    stmt = (
        select(
            RequestLog.provider_used.label("provider_used"),
            RequestLog.model.label("model"),
            func.count(RequestLog.id).label("requests"),
            func.coalesce(func.sum(RequestLog.total_tokens), 0).label("total_tokens"),
            func.coalesce(func.sum(RequestLog.cost_usd), 0.0).label("cost_usd"),
            func.coalesce(func.sum(RequestLog.saved_usd), 0.0).label("saved_usd"),
            func.coalesce(func.avg(RequestLog.latency_ms), 0.0).label("avg_latency_ms"),
        )
        .group_by(RequestLog.provider_used, RequestLog.model)
        .order_by(func.count(RequestLog.id).desc())
    )
    if project_id is not None:
        stmt = stmt.where(RequestLog.project_id == project_id)

    rows = (await db.execute(stmt)).all()
    return [
        ProviderUsageBreakdown(
            provider_used=str(row.provider_used),
            model=str(row.model),
            requests=int(row.requests or 0),
            total_tokens=int(row.total_tokens or 0),
            cost_usd=round(float(row.cost_usd or 0.0), 6),
            saved_usd=round(float(row.saved_usd or 0.0), 6),
            avg_latency_ms=round(float(row.avg_latency_ms or 0.0), 3),
        )
        for row in rows
    ]
