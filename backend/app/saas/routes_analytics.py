"""SaaS Telemetry & Cost-Savings Analytics Routes (Sub-Group 5)."""

from __future__ import annotations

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


@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    project_id: str | None = Query(default=None),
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
