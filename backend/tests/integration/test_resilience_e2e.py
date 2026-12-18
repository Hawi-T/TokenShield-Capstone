"""End-to-end resilience tests: CircuitBreaker + failover against mock_llm failure modes."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

# Allow importing standalone mock_llm/server.py from monorepo root
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.cache.exact_cache import ExactCache  # noqa: E402
from app.cache.vector_index import SemanticVectorIndex  # noqa: E402
from app.config import Settings  # noqa: E402
from app.gateway.providers import LLMProviderClient  # noqa: E402
from app.gateway.proxy import GatewayPipeline  # noqa: E402
from app.gateway.rate_limiter import TokenBucketRateLimiter  # noqa: E402
from app.main import create_app  # noqa: E402
from app.resilience.anomaly import CostAnomalyDetector, SpendMetrics  # noqa: E402
from app.resilience.circuit_breaker import CircuitBreaker, CircuitState  # noqa: E402
from app.resilience.loop_detector import SemanticLoopDetector  # noqa: E402
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext  # noqa: E402
from app.security.auth import AuthService  # noqa: E402
from app.security.injection_guard import InjectionGuard  # noqa: E402
from app.security.pii_redactor import PIIRedactor  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402

PRIMARY_HOST = "primary.mock.local"
FALLBACK_HOST = "fallback.mock.local"
PRIMARY_URL = f"http://{PRIMARY_HOST}"
FALLBACK_URL = f"http://{FALLBACK_HOST}"


class DualProviderRouter:
    """ASGI multiplexer routing primary/fallback hosts to the real mock_llm app.

    The ``X-Mock-Mode`` failure-injection header is forwarded only to the primary
    host; the fallback always runs in ``normal`` mode, simulating an independent
    healthy provider behind the same mock implementation.
    """

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await mock_llm_app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        host = headers.get(b"host", b"").decode()
        self.calls.append(host)
        if FALLBACK_HOST in host:
            scope = dict(
                scope,
                headers=[
                    (k, v) for k, v in scope["headers"] if k.lower() != b"x-mock-mode"
                ],
            )
        await mock_llm_app(scope, receive, send)


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _make_settings(**overrides: Any) -> Settings:
    base = {
        "primary_provider_url": PRIMARY_URL,
        "fallback_provider_url": FALLBACK_URL,
    }
    base.update(overrides)
    return Settings(**base)


def _make_context(mock_mode: str | None = None, content: str = "resilience e2e") -> GatewayContext:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=(ChatMessage(role="user", content=content),),
        temperature=0.0,
        max_tokens=8,
    )
    extra = {"X-Mock-Mode": mock_mode} if mock_mode else {}
    return GatewayContext.from_request(req, extra_headers=extra)


def _count_calls(router: DualProviderRouter, host: str) -> int:
    return sum(1 for h in router.calls if host in h)


@pytest.mark.parametrize("mock_mode", ["429", "500"])
async def test_mock_failure_mode_trips_breaker_and_fails_over(mock_mode: str) -> None:
    """Repeated mock_llm 429/500 responses open the primary circuit; fallback serves traffic."""
    router = DualProviderRouter()
    transport = httpx.ASGITransport(app=router)
    settings = _make_settings()

    async with httpx.AsyncClient(transport=transport) as http_client:
        cb = CircuitBreaker(failure_threshold=3, recovery_seconds=60)
        client = LLMProviderClient(settings=settings, http_client=http_client, circuit_breaker=cb)
        ctx = _make_context(mock_mode=mock_mode)

        for _ in range(3):
            resp = await client.complete(ctx)
            assert resp.tokenshield_meta.provider_used == "fallback_provider"

        assert await cb.get_state("primary_mock_llm") is CircuitState.OPEN
        primary_calls_after_open = _count_calls(router, PRIMARY_HOST)

        resp = await client.complete(ctx)
        assert resp.tokenshield_meta.provider_used == "fallback_provider"
        # OPEN circuit short-circuits the primary entirely — no upstream call made.
        assert _count_calls(router, PRIMARY_HOST) == primary_calls_after_open
        assert _count_calls(router, FALLBACK_HOST) == 4


@pytest.mark.parametrize("mock_mode", ["429", "500"])
async def test_half_open_probe_recovers_or_reopens(mock_mode: str) -> None:
    """After the recovery window a single probe is admitted; its outcome decides the next state."""
    router = DualProviderRouter()
    transport = httpx.ASGITransport(app=router)
    settings = _make_settings()

    clock = _FakeClock()
    async with httpx.AsyncClient(transport=transport) as http_client:
        cb = CircuitBreaker(failure_threshold=1, recovery_seconds=30, clock=clock)
        client = LLMProviderClient(settings=settings, http_client=http_client, circuit_breaker=cb)

        # One mock failure opens the primary circuit; fallback absorbs the request.
        resp = await client.complete(_make_context(mock_mode=mock_mode))
        assert resp.tokenshield_meta.provider_used == "fallback_provider"
        assert await cb.get_state("primary_mock_llm") is CircuitState.OPEN

        # Probe still hits the failing mock -> circuit re-opens.
        clock.advance(30)
        resp = await client.complete(_make_context(mock_mode=mock_mode))
        assert resp.tokenshield_meta.provider_used == "fallback_provider"
        assert await cb.get_state("primary_mock_llm") is CircuitState.OPEN

        # Provider recovers: the next probe succeeds and closes the circuit.
        clock.advance(30)
        resp = await client.complete(_make_context(mock_mode=None))
        assert resp.tokenshield_meta.provider_used == "primary_mock_llm"
        assert await cb.get_state("primary_mock_llm") is CircuitState.CLOSED

        # Subsequent traffic flows to the healthy primary again.
        resp = await client.complete(_make_context(mock_mode=None))
        assert resp.tokenshield_meta.provider_used == "primary_mock_llm"


async def test_upstream_timeout_trips_breaker_and_fails_over() -> None:
    """Transport-level timeouts (recorded as 5xx) count toward opening the circuit."""
    called_hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        called_hosts.append(host)
        if host == PRIMARY_HOST:
            raise httpx.ReadTimeout("Upstream timed out", request=request)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-timeout",
                "object": "chat.completion",
                "created": 1700000000,
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "fallback ok"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
            },
        )

    settings = _make_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        cb = CircuitBreaker(failure_threshold=2, recovery_seconds=60)
        client = LLMProviderClient(settings=settings, http_client=http_client, circuit_breaker=cb)
        ctx = _make_context()

        for _ in range(2):
            resp = await client.complete(ctx)
            assert resp.tokenshield_meta.provider_used == "fallback_provider"

        assert await cb.get_state("primary_mock_llm") is CircuitState.OPEN
        primary_calls = called_hosts.count(PRIMARY_HOST)

        resp = await client.complete(ctx)
        assert resp.tokenshield_meta.provider_used == "fallback_provider"
        assert called_hosts.count(PRIMARY_HOST) == primary_calls


async def test_gateway_end_to_end_failover_via_mock_llm_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Full gateway pipeline: mock_llm 429 on primary fails over to fallback."""
    router = DualProviderRouter()
    transport = httpx.ASGITransport(app=router)
    settings = _make_settings(circuit_breaker_failure_threshold=2, circuit_breaker_recovery_seconds=60)

    async def _no_anomalies(project_id: str) -> SpendMetrics:
        return SpendMetrics(monthly_budget_usd=100.0, monthly_spend_usd=0.0, recent_request_costs_usd=())

    async with httpx.AsyncClient(transport=transport) as http_client:
        cb = CircuitBreaker(
            failure_threshold=settings.circuit_breaker_failure_threshold,
            recovery_seconds=settings.circuit_breaker_recovery_seconds,
        )
        pipeline = GatewayPipeline(
            auth_service=AuthService(settings=settings),
            pii_redactor=PIIRedactor(),
            injection_guard=InjectionGuard(),
            rate_limiter=TokenBucketRateLimiter(capacity=60, refill_per_sec=1.0),
            loop_detector=SemanticLoopDetector(window_size=5),
            exact_cache=ExactCache(ttl_seconds=3600),
            vector_index=SemanticVectorIndex(similarity_threshold=0.88),
            anomaly_detector=CostAnomalyDetector(metrics_loader=_no_anomalies),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )

        test_app = create_app()
        test_app.state.gateway_pipeline = pipeline
        monkeypatch.setattr("app.gateway.proxy.log_request_telemetry", _noop_telemetry)

        gateway_transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            for idx in range(2):
                resp = await client.post(
                    "/v1/chat/completions",
                    headers={"X-Mock-Mode": "429"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [{"role": "user", "content": f"gateway failover #{idx}"}],
                        "max_tokens": 8,
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["tokenshield_meta"]["provider_used"] == "fallback_provider"

            assert await cb.get_state("primary_mock_llm") is CircuitState.OPEN
            primary_calls = _count_calls(router, PRIMARY_HOST)

            resp = await client.post(
                "/v1/chat/completions",
                headers={"X-Mock-Mode": "429"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "gateway failover #2"}],
                    "max_tokens": 8,
                },
            )
            assert resp.status_code == 200
            assert resp.json()["tokenshield_meta"]["provider_used"] == "fallback_provider"
            assert _count_calls(router, PRIMARY_HOST) == primary_calls


async def _noop_telemetry(*args: Any, **kwargs: Any) -> None:
    return None
