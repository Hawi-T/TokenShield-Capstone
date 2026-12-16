"""Unit tests for CostAnomalyDetector rolling Z-score & budget caps (FR-RES-03)."""

from __future__ import annotations

import pytest
from app.resilience.anomaly import (
    CostAnomalyDetector,
    SpendMetrics,
    rolling_zscore,
)
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext


def _make_ctx(
    project_id: str | None = "proj-1",
    model: str = "gpt-4o-mini",
    content: str = "Hello",
    max_tokens: int | None = None,
) -> GatewayContext:
    req = ChatCompletionRequest(
        model=model,
        messages=(ChatMessage(role="user", content=content),),
        max_tokens=max_tokens,
    )
    ctx = GatewayContext.from_request(req)
    if project_id is None:
        return ctx
    return ctx.model_copy(update={"project_id": project_id})


def _loader(metrics: SpendMetrics | None):
    calls: list[str] = []

    async def load(project_id: str) -> SpendMetrics | None:
        calls.append(project_id)
        return metrics

    load.calls = calls  # type: ignore[attr-defined]
    return load


def _detector(metrics: SpendMetrics | None, **kwargs) -> CostAnomalyDetector:
    return CostAnomalyDetector(metrics_loader=_loader(metrics), **kwargs)


def test_rolling_zscore_basic_statistics() -> None:
    samples = [1.0, 2.0, 3.0, 4.0, 5.0]
    # mean=3, sample stdev=sqrt(2.5)~1.5811 -> z(5)=(5-3)/1.5811~1.2649
    z = rolling_zscore(samples, 5.0)
    assert z == pytest.approx(1.2649, abs=1e-3)


def test_rolling_zscore_insufficient_samples_returns_none() -> None:
    assert rolling_zscore([0.5], 10.0) is None
    assert rolling_zscore([], 10.0) is None


def test_rolling_zscore_zero_stdev_flags_spike() -> None:
    assert rolling_zscore([0.001] * 10, 0.001) == 0.0
    assert rolling_zscore([0.001] * 10, 0.5) == float("inf")


async def test_missing_project_id_passes_through_without_loading() -> None:
    loader = _loader(SpendMetrics(100.0, 500.0, (1.0,) * 20))
    detector = CostAnomalyDetector(metrics_loader=loader)
    ctx = _make_ctx(project_id=None)
    result = await detector.check_budget(ctx)
    assert result.blocked_reason is None
    assert loader.calls == []


async def test_monthly_budget_exceeded_blocks_request() -> None:
    metrics = SpendMetrics(
        monthly_budget_usd=10.0,
        monthly_spend_usd=10.0,
        recent_request_costs_usd=(0.001,) * 20,
    )
    detector = _detector(metrics)
    result = await detector.check_budget(_make_ctx())
    assert result.blocked_reason == "monthly_budget_exceeded"
    assert result.debug_notes["monthly_budget_usd"] == 10.0


async def test_budget_allows_request_when_spend_below_cap() -> None:
    metrics = SpendMetrics(
        monthly_budget_usd=10.0,
        monthly_spend_usd=1.0,
        recent_request_costs_usd=(0.001,) * 20,
    )
    detector = _detector(metrics)
    result = await detector.check_budget(_make_ctx())
    assert result.blocked_reason is None


async def test_zero_budget_disables_cap() -> None:
    metrics = SpendMetrics(
        monthly_budget_usd=0.0,
        monthly_spend_usd=999.0,
        recent_request_costs_usd=(0.001,) * 20,
    )
    detector = _detector(metrics)
    result = await detector.check_budget(_make_ctx())
    assert result.blocked_reason is None


async def test_spend_anomaly_blocks_statistical_outlier() -> None:
    # Flat tiny history; a request with huge max_tokens is an extreme outlier.
    metrics = SpendMetrics(
        monthly_budget_usd=1000.0,
        monthly_spend_usd=0.0,
        recent_request_costs_usd=(0.001,) * 30,
    )
    detector = _detector(metrics, min_samples=8)
    result = await detector.check_budget(_make_ctx(max_tokens=100_000))
    assert result.blocked_reason == "spend_anomaly_detected"
    assert result.debug_notes["zscore"] == float("inf")


async def test_normal_request_within_distribution_passes() -> None:
    metrics = SpendMetrics(
        monthly_budget_usd=1000.0,
        monthly_spend_usd=0.0,
        recent_request_costs_usd=(0.008, 0.010, 0.009, 0.011, 0.0085, 0.0095, 0.0105, 0.009),
    )
    detector = _detector(metrics, min_samples=8)
    result = await detector.check_budget(_make_ctx(content="hi", max_tokens=16))
    assert result.blocked_reason is None


async def test_insufficient_samples_skips_anomaly_check() -> None:
    metrics = SpendMetrics(
        monthly_budget_usd=1000.0,
        monthly_spend_usd=0.0,
        recent_request_costs_usd=(0.001,) * 3,
    )
    detector = _detector(metrics, min_samples=8)
    result = await detector.check_budget(_make_ctx(max_tokens=100_000))
    assert result.blocked_reason is None


async def test_metrics_loader_failure_degrades_to_passthrough() -> None:
    async def failing_loader(project_id: str) -> SpendMetrics | None:
        raise ConnectionError("postgres unreachable")

    detector = CostAnomalyDetector(metrics_loader=failing_loader)
    result = await detector.check_budget(_make_ctx())
    assert result.blocked_reason is None


async def test_metrics_loader_returning_none_passes_through() -> None:
    detector = _detector(None)
    result = await detector.check_budget(_make_ctx())
    assert result.blocked_reason is None
