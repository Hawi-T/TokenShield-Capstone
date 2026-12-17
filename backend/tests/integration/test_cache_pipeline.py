"""Integration tests for Two-Tier Caching (Exact + HNSW Semantic) inside Gateway Proxy."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.cache.exact_cache import ExactCache  # noqa: E402
from app.cache.intent_verifier import IntentVerifier  # noqa: E402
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
from app.schemas.gateway import GatewayContext  # noqa: E402
from app.security.auth import AuthService  # noqa: E402
from app.security.injection_guard import InjectionGuard  # noqa: E402
from app.security.pii_redactor import PIIRedactor  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        _ = ex
        self.data[key] = value
        return True


class _PermissiveVerifier(IntentVerifier):
    async def verify(
        self,
        ctx: GatewayContext,
        candidate_prompt: str,
        similarity_score: float,
    ) -> tuple[bool, float]:
        _ = (ctx, candidate_prompt)
        return True, similarity_score


async def test_gateway_two_tier_cache_exact_semantic_and_tenant_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(proxy_module, "log_request_telemetry", AsyncMock())

    upstream_calls = 0

    class _CountingMockRouter:
        async def __call__(self, scope: dict, receive: object, send: object) -> None:
            nonlocal upstream_calls
            if scope["type"] == "http" and scope.get("path") == "/v1/chat/completions":
                upstream_calls += 1
            await mock_llm_app(scope, receive, send)

    class _HeaderTenantAuth(AuthService):
        async def authenticate(self, authorization: str | None, ctx: GatewayContext) -> GatewayContext:
            _ = authorization
            tenant = ctx.extra_headers.get("x-test-tenant", "tenant-a")
            return ctx.model_copy(update={"org_id": f"org-{tenant}", "project_id": tenant})

    test_app = create_app()
    fake_redis = _FakeRedis()
    mock_transport = httpx.ASGITransport(app=_CountingMockRouter())

    async with httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001") as http_client:
        settings = Settings()
        cb = CircuitBreaker()
        test_app.state.gateway_pipeline = GatewayPipeline(
            auth_service=_HeaderTenantAuth(settings=settings),
            pii_redactor=PIIRedactor(),
            injection_guard=InjectionGuard(),
            rate_limiter=TokenBucketRateLimiter(capacity=100, refill_per_sec=10.0),
            loop_detector=SemanticLoopDetector(),
            exact_cache=ExactCache(ttl_seconds=3600, redis_client=fake_redis),
            vector_index=SemanticVectorIndex(
                intent_verifier=_PermissiveVerifier(),
                similarity_threshold=0.80,
            ),
            anomaly_detector=CostAnomalyDetector(metrics_loader=lambda _pid: asyncio.sleep(0, result=None)),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )

        gateway_transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            # 1. Tenant A first request -> cache miss, hits mock_llm
            r1 = await client.post(
                "/v1/chat/completions",
                headers={"X-Test-Tenant": "tenant-a"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "How do I reverse a linked list in Python?"}],
                    "temperature": 0.0,
                },
            )
            assert r1.status_code == 200
            assert r1.json()["tokenshield_meta"]["cache_hit"] is False
            assert r1.json()["tokenshield_meta"]["provider_used"] == "primary_mock_llm"
            assert upstream_calls == 1

            # 2. Tenant A exact repeat -> Tier-1 Exact Cache hit (0 upstream calls)
            r2 = await client.post(
                "/v1/chat/completions",
                headers={"X-Test-Tenant": "tenant-a"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "How do I reverse a linked list in Python?"}],
                    "temperature": 0.0,
                },
            )
            assert r2.status_code == 200
            assert r2.json()["tokenshield_meta"]["cache_hit"] is True
            assert r2.json()["tokenshield_meta"]["cache_tier"] == "exact"
            assert r2.json()["tokenshield_meta"]["cost_usd"] == 0.0
            assert r2.json()["tokenshield_meta"]["saved_usd"] > 0.0
            assert upstream_calls == 1

            # 3. Tenant A paraphrase -> Tier-2 Semantic Cache hit (0 upstream calls)
            r3 = await client.post(
                "/v1/chat/completions",
                headers={"X-Test-Tenant": "tenant-a"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "How can I reverse a linked list in Python?"}],
                    "temperature": 0.0,
                },
            )
            assert r3.status_code == 200
            assert r3.json()["tokenshield_meta"]["cache_hit"] is True
            assert r3.json()["tokenshield_meta"]["cache_tier"] == "semantic"
            assert upstream_calls == 1

            # 4. Tenant B identical prompt -> MUST miss (strict tenant isolation)
            r4 = await client.post(
                "/v1/chat/completions",
                headers={"X-Test-Tenant": "tenant-b"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "How do I reverse a linked list in Python?"}],
                    "temperature": 0.0,
                },
            )
            assert r4.status_code == 200
            assert r4.json()["tokenshield_meta"]["cache_hit"] is False
            assert upstream_calls == 2
