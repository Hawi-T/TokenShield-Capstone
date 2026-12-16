"""Cost-Anomaly & Monthly Budget Circuit Breaker (Sub-Group 3, FR-RES-03)."""

from __future__ import annotations

import logging
import math
import statistics
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from app.gateway.providers import estimate_cost_usd
from app.schemas.gateway import GatewayContext

if TYPE_CHECKING:
    from app.saas.database import DatabaseManager

logger = logging.getLogger(__name__)

CHARS_PER_TOKEN_ESTIMATE = 4


@dataclass(frozen=True)
class SpendMetrics:
    """Snapshot of a project's spend used by the anomaly detector."""

    monthly_budget_usd: float
    monthly_spend_usd: float
    recent_request_costs_usd: tuple[float, ...]


SpendMetricsLoader = Callable[[str], Awaitable[SpendMetrics | None]]


def rolling_zscore(samples: Sequence[float], current: float) -> float | None:
    """Compute the Z-score of `current` against `samples`.

    Returns ``None`` when fewer than two samples are available. A zero standard
    deviation yields ``0.0`` for values at the mean and ``inf`` for anything
    above it, so a flat spend history still flags genuine spikes.
    """
    values = [float(v) for v in samples if v >= 0.0]
    if len(values) < 2:
        return None
    mean = statistics.fmean(values)
    try:
        stdev = statistics.stdev(values)
    except statistics.StatisticsError:
        return None
    if stdev == 0.0:
        return 0.0 if current <= mean else math.inf
    return (current - mean) / stdev


class CostAnomalyDetector:
    """Evaluates project spend velocity and monthly budget caps before LLM dispatch (FR-RES-03).

    Two independent guards run per request:

    1. **Monthly budget cap** — blocks with ``monthly_budget_exceeded`` when
       ``monthly_spend + estimated_request_cost`` would exceed the project's
       ``monthly_budget_usd``.
    2. **Spend-spike anomaly** — computes the rolling Z-score of the estimated
       cost of the incoming request against the project's recent per-request
       costs (last ``window_hours``). A Z-score above ``zscore_threshold``
       blocks with ``spend_anomaly_detected``.

    Spend metrics are loaded via an injectable ``metrics_loader``; the default
    queries PostgreSQL ``request_logs``/``projects`` through ``db_manager``.
    Any metrics failure degrades to a pass-through so telemetry outages never
    take down the gateway.
    """

    def __init__(
        self,
        db_manager: DatabaseManager | None = None,
        metrics_loader: SpendMetricsLoader | None = None,
        zscore_threshold: float = 3.0,
        min_samples: int = 8,
        window_hours: int = 24,
        default_monthly_budget_usd: float = 100.0,
        fallback_completion_tokens: int = 256,
    ) -> None:
        self._db_manager = db_manager
        self._metrics_loader = metrics_loader
        self.zscore_threshold = zscore_threshold
        self.min_samples = min_samples
        self.window_hours = window_hours
        self.default_monthly_budget_usd = default_monthly_budget_usd
        self.fallback_completion_tokens = fallback_completion_tokens

    async def check_budget(self, ctx: GatewayContext) -> GatewayContext:
        """Verify project has remaining budget and no anomalous spend spike."""
        project_id = ctx.project_id
        if project_id is None:
            return ctx

        metrics = await self._load_metrics(project_id)
        if metrics is None:
            return ctx

        estimated_cost = self._estimate_request_cost(ctx)

        if metrics.monthly_budget_usd > 0.0 and (
            metrics.monthly_spend_usd + estimated_cost > metrics.monthly_budget_usd
        ):
            return ctx.model_copy(
                update={
                    "blocked_reason": "monthly_budget_exceeded",
                    "debug_notes": {
                        **ctx.debug_notes,
                        "monthly_budget_usd": metrics.monthly_budget_usd,
                        "monthly_spend_usd": metrics.monthly_spend_usd,
                        "estimated_cost_usd": estimated_cost,
                    },
                }
            )

        recent = metrics.recent_request_costs_usd
        if len(recent) >= self.min_samples:
            zscore = rolling_zscore(recent, estimated_cost)
            if zscore is not None and zscore > self.zscore_threshold:
                return ctx.model_copy(
                    update={
                        "blocked_reason": "spend_anomaly_detected",
                        "debug_notes": {
                            **ctx.debug_notes,
                            "zscore": zscore,
                            "zscore_threshold": self.zscore_threshold,
                            "sample_count": len(recent),
                            "estimated_cost_usd": estimated_cost,
                        },
                    }
                )

        return ctx

    def _estimate_request_cost(self, ctx: GatewayContext) -> float:
        """Estimate the USD cost of the incoming request before dispatch."""
        prompt_tokens = max(1, len(ctx.prompt_text) // CHARS_PER_TOKEN_ESTIMATE)
        completion_tokens = ctx.request.max_tokens or self.fallback_completion_tokens
        return estimate_cost_usd(ctx.request.model, prompt_tokens, completion_tokens)

    async def _load_metrics(self, project_id: str) -> SpendMetrics | None:
        """Load spend metrics, returning None (pass-through) on any failure."""
        loader = self._metrics_loader or self._postgres_metrics_loader
        try:
            return await loader(project_id)
        except Exception as exc:
            logger.debug("Spend metrics unavailable for project %s: %s", project_id, exc)
            return None

    async def _postgres_metrics_loader(self, project_id: str) -> SpendMetrics:
        """Default loader: aggregate ``request_logs`` spend for the project."""
        from sqlalchemy import func, select

        from app.saas.database import get_db_manager
        from app.saas.models import Project, RequestLog

        manager = self._db_manager or get_db_manager()
        now = datetime.now(UTC)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        window_start = now - timedelta(hours=self.window_hours)

        async with manager.session_factory() as session:
            project = await session.get(Project, project_id)
            budget = (
                float(project.monthly_budget_usd)
                if project is not None
                else self.default_monthly_budget_usd
            )
            monthly_spend = await session.scalar(
                select(func.coalesce(func.sum(RequestLog.cost_usd), 0.0)).where(
                    RequestLog.project_id == project_id,
                    RequestLog.created_at >= month_start,
                )
            )
            cost_rows = (
                await session.scalars(
                    select(RequestLog.cost_usd)
                    .where(
                        RequestLog.project_id == project_id,
                        RequestLog.created_at >= window_start,
                    )
                    .order_by(RequestLog.created_at.desc())
                    .limit(500)
                )
            ).all()

        return SpendMetrics(
            monthly_budget_usd=budget,
            monthly_spend_usd=float(monthly_spend or 0.0),
            recent_request_costs_usd=tuple(float(c) for c in cost_rows),
        )


__all__ = ["CostAnomalyDetector", "SpendMetrics", "rolling_zscore"]
