"""Integration tests for Gateway Proxy frozen pipeline & atomic rate limiting."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.cache.exact_cache import ExactCache  # noqa: E402
from app.cache.vector_index import SemanticVectorIndex  # noqa: E402
from app.config import Settings  # noqa: E402
from app.gateway import proxy as proxy_module  # noqa: E402
from app.gateway.providers import LLMProviderClient  # noqa: E402
from app.gateway.proxy import GatewayPipeline  # noqa: E402
from app.gateway.rate_limiter import TokenBucketRateLimiter  # noqa: E402
from app.main import create_app  # noqa: E402
from app.resilience.anomaly import CostAnomalyDetector  # noqa: E402
from app.resilience.circuit_breaker import CircuitBreaker  # noqa: E402
from app.resilience.loop_detector import SemanticLoopDetector  # noqa: E402
from app.schemas.gateway import (  # noqa: E402
    ChatChoice,
    ChatCompletionResponse,
    ChatMessage,
    GatewayContext,
    TokenShieldMeta,
    UsageInfo,
)
from app.security.auth import AuthService  # noqa: E402
from app.security.injection_guard import InjectionGuard  # noqa: E402
from app.security.pii_redactor import PIIRedactor  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402


def _make_cached_response() -> ChatCompletionResponse:
    return ChatCompletionResponse(
        id="chatcmpl-cached-1",
        created=1700000000,
        model="gpt-4o-mini",
        choices=(
            ChatChoice(
                index=0,
                message=ChatMessage(role="assistant", content="cached answer"),
            ),
        ),
        usage=UsageInfo(prompt_tokens=4, completion_tokens=2, total_tokens=6),
        tokenshield_meta=TokenShieldMeta(
            cache_hit=False,
            cache_tier="none",
            latency_ms=10.0,
            cost_usd=0.0001,
            saved_usd=0.0,
            provider_used="primary_mock_llm",
        ),
    )


async def test_proxy_rate_limit_returns_429_with_retry_after_and_logs_telemetry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    async with httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001") as http_client:
        settings = Settings(default_rate_limit_capacity=2, default_rate_limit_refill_per_sec=0.5)
        cb = CircuitBreaker()
        pipeline = GatewayPipeline(
            auth_service=AuthService(settings=settings),
            pii_redactor=PIIRedactor(),
            injection_guard=InjectionGuard(),
            rate_limiter=TokenBucketRateLimiter(capacity=2, refill_per_sec=0.5),
            loop_detector=SemanticLoopDetector(),
            exact_cache=ExactCache(),
            vector_index=SemanticVectorIndex(),
            anomaly_detector=CostAnomalyDetector(metrics_loader=lambda _pid: asyncio.sleep(0, result=None)),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )
        test_app.state.gateway_pipeline = pipeline

        telemetry_spy = AsyncMock()
        monkeypatch.setattr(proxy_module, "log_request_telemetry", telemetry_spy)

        payload = {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "Check rate limiter"}],
        }
        gateway_transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            assert (await client.post("/v1/chat/completions", json=payload)).status_code == 200
            assert (await client.post("/v1/chat/completions", json=payload)).status_code == 200

            limited = await client.post("/v1/chat/completions", json=payload)

    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "2"
    assert limited.json()["detail"]["blocked_reason"] == "rate_limit_exceeded"
    assert telemetry_spy.await_count == 3
    blocked_call_args = telemetry_spy.await_args_list[2].args
    assert blocked_call_args[1].tokenshield_meta.blocked_reason == "rate_limit_exceeded"
    assert blocked_call_args[2] == 429


async def test_proxy_enforces_frozen_7_stage_pipeline_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    class _AuthSpy(AuthService):
        async def authenticate(self, authorization: str | None, ctx: GatewayContext) -> GatewayContext:
            calls.append("1_auth")
            return await super().authenticate(authorization, ctx)

    class _PIISpy(PIIRedactor):
        async def redact(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("1_pii")
            return await super().redact(ctx)

    class _InjectionSpy(InjectionGuard):
        async def inspect(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("1_injection")
            return await super().inspect(ctx)

    class _RateSpy(TokenBucketRateLimiter):
        async def consume(self, ctx: GatewayContext, tokens: int = 1) -> GatewayContext:
            calls.append("2_rate_limit")
            return await super().consume(ctx, tokens)

    class _LoopSpy(SemanticLoopDetector):
        async def check(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("3_loop")
            return await super().check(ctx)

    class _ExactSpy(ExactCache):
        async def lookup(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("4_exact_cache")
            return await super().lookup(ctx)

    class _VectorSpy(SemanticVectorIndex):
        async def lookup(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("5_semantic_cache")
            return await super().lookup(ctx)

    class _AnomalySpy(CostAnomalyDetector):
        async def check_budget(self, ctx: GatewayContext) -> GatewayContext:
            calls.append("6_anomaly")
            return await super().check_budget(ctx)

    async def _telemetry_spy(*args: Any, **kwargs: Any) -> None:
        calls.append("7_telemetry")

    monkeypatch.setattr(proxy_module, "log_request_telemetry", _telemetry_spy)

    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    async with httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001") as http_client:
        settings = Settings()
        cb = CircuitBreaker()
        test_app.state.gateway_pipeline = GatewayPipeline(
            auth_service=_AuthSpy(settings=settings),
            pii_redactor=_PIISpy(),
            injection_guard=_InjectionSpy(),
            rate_limiter=_RateSpy(capacity=10, refill_per_sec=1.0),
            loop_detector=_LoopSpy(),
            exact_cache=_ExactSpy(),
            vector_index=_VectorSpy(),
            anomaly_detector=_AnomalySpy(metrics_loader=lambda _pid: asyncio.sleep(0, result=None)),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )

        gateway_transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            resp = await client.post(
                "/v1/chat/completions",
                json={"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "order check"}]},
            )

    assert resp.status_code == 200
    assert calls == [
        "1_auth",
        "1_pii",
        "1_injection",
        "2_rate_limit",
        "3_loop",
        "4_exact_cache",
        "5_semantic_cache",
        "6_anomaly",
        "7_telemetry",
    ]


@pytest.mark.parametrize(
    "stage,expected_status,expected_reason",
    [
        ("injection", 400, "prompt_injection_detected"),
        ("loop", 429, "semantic_loop_detected"),
        ("budget", 402, "monthly_budget_exceeded"),
    ],
)
async def test_proxy_blocked_stages_log_telemetry_and_return_expected_status(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    expected_status: int,
    expected_reason: str,
) -> None:
    class _InjectionBlock(InjectionGuard):
        async def inspect(self, ctx: GatewayContext) -> GatewayContext:
            return ctx.model_copy(update={"blocked_reason": "prompt_injection_detected"})

    class _LoopBlock(SemanticLoopDetector):
        async def check(self, ctx: GatewayContext) -> GatewayContext:
            return ctx.model_copy(update={"loop_detected": True, "blocked_reason": "semantic_loop_detected"})

    class _BudgetBlock(CostAnomalyDetector):
        async def check_budget(self, ctx: GatewayContext) -> GatewayContext:
            return ctx.model_copy(update={"blocked_reason": "monthly_budget_exceeded"})

    telemetry_spy = AsyncMock()
    monkeypatch.setattr(proxy_module, "log_request_telemetry", telemetry_spy)

    test_app = create_app()
    settings = Settings()
    cb = CircuitBreaker()
    test_app.state.gateway_pipeline = GatewayPipeline(
        auth_service=AuthService(settings=settings),
        pii_redactor=PIIRedactor(),
        injection_guard=_InjectionBlock() if stage == "injection" else InjectionGuard(),
        rate_limiter=TokenBucketRateLimiter(),
        loop_detector=_LoopBlock() if stage == "loop" else SemanticLoopDetector(),
        exact_cache=ExactCache(),
        vector_index=SemanticVectorIndex(),
        anomaly_detector=_BudgetBlock() if stage == "budget" else CostAnomalyDetector(),
        circuit_breaker=cb,
        provider_client=LLMProviderClient(settings=settings, circuit_breaker=cb),
    )

    gateway_transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/chat/completions",
            json={"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "block test"}]},
        )

    assert resp.status_code == expected_status
    assert resp.json()["detail"]["blocked_reason"] == expected_reason
    telemetry_spy.assert_awaited_once()
    assert telemetry_spy.await_args.args[2] == expected_status


@pytest.mark.parametrize("tier", ["exact", "semantic"])
async def test_proxy_cache_hits_short_circuit_upstream_and_log_savings(
    monkeypatch: pytest.MonkeyPatch,
    tier: str,
) -> None:
    cached = _make_cached_response()

    class _ExactHit(ExactCache):
        async def lookup(self, ctx: GatewayContext) -> GatewayContext:
            return ctx.model_copy(
                update={"cache_hit": True, "cache_tier": "exact", "cached_response": cached}
            )

    class _VectorHit(SemanticVectorIndex):
        async def lookup(self, ctx: GatewayContext) -> GatewayContext:
            return ctx.model_copy(
                update={
                    "cache_hit": True,
                    "cache_tier": "semantic",
                    "similarity_score": 0.96,
                    "cached_response": cached,
                }
            )

    telemetry_spy = AsyncMock()
    monkeypatch.setattr(proxy_module, "log_request_telemetry", telemetry_spy)

    test_app = create_app()
    settings = Settings()
    cb = CircuitBreaker()
    test_app.state.gateway_pipeline = GatewayPipeline(
        auth_service=AuthService(settings=settings),
        pii_redactor=PIIRedactor(),
        injection_guard=InjectionGuard(),
        rate_limiter=TokenBucketRateLimiter(),
        loop_detector=SemanticLoopDetector(),
        exact_cache=_ExactHit() if tier == "exact" else ExactCache(),
        vector_index=_VectorHit() if tier == "semantic" else SemanticVectorIndex(),
        anomaly_detector=CostAnomalyDetector(),
        circuit_breaker=cb,
        provider_client=LLMProviderClient(settings=settings, circuit_breaker=cb),
    )

    gateway_transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/chat/completions",
            json={"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "cache hit"}]},
        )

    assert resp.status_code == 200
    meta = resp.json()["tokenshield_meta"]
    assert meta["cache_hit"] is True
    assert meta["cache_tier"] == tier
    assert meta["provider_used"] == "cache"
    assert meta["cost_usd"] == 0.0
    assert meta["saved_usd"] == 0.0001
    telemetry_spy.assert_awaited_once()


async def test_proxy_200_concurrent_requests_enforce_exact_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NFR-03 end-to-end: 200 concurrent gateway calls with capacity=20 allow exactly 20."""
    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    monkeypatch.setattr(proxy_module, "log_request_telemetry", AsyncMock())

    async with httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001") as http_client:
        settings = Settings()
        cb = CircuitBreaker()
        test_app.state.gateway_pipeline = GatewayPipeline(
            auth_service=AuthService(settings=settings),
            pii_redactor=PIIRedactor(),
            injection_guard=InjectionGuard(),
            rate_limiter=TokenBucketRateLimiter(capacity=20, refill_per_sec=0.0),
            loop_detector=SemanticLoopDetector(),
            exact_cache=ExactCache(),
            vector_index=SemanticVectorIndex(),
            anomaly_detector=CostAnomalyDetector(metrics_loader=lambda _pid: asyncio.sleep(0, result=None)),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )

        gateway_transport = httpx.ASGITransport(app=test_app)
        payload = {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "concurrent gateway burst"}],
        }
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            responses = await asyncio.gather(
                *(client.post("/v1/chat/completions", json=payload) for _ in range(200))
            )

    statuses = [r.status_code for r in responses]
    assert statuses.count(200) == 20
    assert statuses.count(429) == 180
    assert all("Retry-After" in r.headers for r in responses if r.status_code == 429)
