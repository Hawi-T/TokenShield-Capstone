"""Unit tests for ExactCache and SemanticVectorIndex (FR-CACHE-01, FR-CACHE-02, FR-CACHE-04, NFR-01)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pytest
from app.cache.exact_cache import ExactCache
from app.cache.intent_verifier import IntentVerifier
from app.cache.vector_index import SemanticVectorIndex
from app.schemas.gateway import (
    ChatChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    GatewayContext,
    TokenShieldMeta,
    UsageInfo,
)
from redis.exceptions import ConnectionError as RedisConnectionError


class _FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _FakeRedisCache:
    def __init__(self) -> None:
        self.store: dict[str, tuple[str, int | None]] = {}

    async def get(self, key: str) -> str | None:
        item = self.store.get(key)
        return item[0] if item is not None else None

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = (value, ex)
        return True


class _AllowAllIntentVerifier(IntentVerifier):
    async def verify(
        self,
        ctx: GatewayContext,
        candidate_prompt: str,
        similarity_score: float,
    ) -> tuple[bool, float]:
        _ = (ctx, candidate_prompt)
        return True, similarity_score


def _make_ctx(
    prompt: str,
    *,
    project_id: str = "proj-a",
    model: str = "gpt-4o-mini",
    temperature: float = 0.0,
) -> GatewayContext:
    req = ChatCompletionRequest(
        model=model,
        messages=(ChatMessage(role="user", content=prompt),),
        temperature=temperature,
    )
    return GatewayContext.from_request(req).model_copy(update={"project_id": project_id})


def _make_response(content: str, *, blocked_reason: str | None = None) -> ChatCompletionResponse:
    return ChatCompletionResponse(
        id="chatcmpl-cache-test",
        created=1700000000,
        model="gpt-4o-mini",
        choices=(ChatChoice(index=0, message=ChatMessage(role="assistant", content=content)),),
        usage=UsageInfo(prompt_tokens=6, completion_tokens=4, total_tokens=10),
        tokenshield_meta=TokenShieldMeta(
            cache_hit=False,
            cache_tier="none",
            latency_ms=15.0,
            cost_usd=0.0002,
            saved_usd=0.0,
            blocked_reason=blocked_reason,
            provider_used="primary_mock_llm",
        ),
    )


def test_exact_cache_invalid_ttl_raises() -> None:
    with pytest.raises(ValueError):
        ExactCache(ttl_seconds=0)


async def test_exact_cache_redis_roundtrip_ttl_and_tenant_isolation() -> None:
    redis = _FakeRedisCache()
    cache = ExactCache(ttl_seconds=120, redis_client=redis)

    ctx_a = _make_ctx("Explain token bucket", project_id="tenant-a")
    ctx_b = _make_ctx("Explain token bucket", project_id="tenant-b")
    ctx_a_temp = _make_ctx("Explain token bucket", project_id="tenant-a", temperature=0.7)

    assert (await cache.lookup(ctx_a)).cache_hit is False

    resp_a = _make_response("Tenant A secret answer")
    await cache.store(ctx_a, resp_a)

    hit_a = await cache.lookup(ctx_a)
    assert hit_a.cache_hit is True
    assert hit_a.cache_tier == "exact"
    assert hit_a.similarity_score == 1.0
    assert hit_a.cached_response is not None
    assert hit_a.cached_response.choices[0].message.content == "Tenant A secret answer"

    key_a = cache.build_cache_key(ctx_a)
    assert redis.store[key_a][1] == 120

    # Strict tenant & temperature isolation
    assert (await cache.lookup(ctx_b)).cache_hit is False
    assert (await cache.lookup(ctx_a_temp)).cache_hit is False


async def test_exact_cache_skips_blocked_and_handles_corrupt_or_redis_errors() -> None:
    class _BrokenRedis:
        async def get(self, key: str) -> bytes | None:
            raise RedisConnectionError("down")

        async def set(self, key: str, value: str, ex: int | None = None) -> None:
            raise RedisConnectionError("down")

    clock = _FakeClock()
    cache = ExactCache(
        ttl_seconds=10, redis_client=_BrokenRedis(), use_memory_fallback=True, clock=clock
    )
    ctx = _make_ctx("hello")

    # Blocked responses must never be cached
    await cache.store(ctx, _make_response("blocked", blocked_reason="prompt_injection_detected"))
    assert (await cache.lookup(ctx)).cache_hit is False

    # Falls back to memory when Redis errors and expires after TTL
    await cache.store(ctx, _make_response("fallback ok"))
    assert (await cache.lookup(ctx)).cache_hit is True
    clock.advance(11.0)
    assert (await cache.lookup(ctx)).cache_hit is False

    # Corrupt Redis JSON is ignored gracefully
    class _CorruptRedis:
        async def get(self, key: str) -> bytes:
            return b"{not-valid-json"

        async def set(self, key: str, value: str, ex: int | None = None) -> None:
            return None

    corrupt_cache = ExactCache(ttl_seconds=60, redis_client=_CorruptRedis())
    assert (await corrupt_cache.lookup(ctx)).cache_hit is False


async def test_vector_index_semantic_hit_tenant_isolation_and_resize() -> None:
    index = SemanticVectorIndex(
        intent_verifier=_AllowAllIntentVerifier(),
        similarity_threshold=0.80,
        initial_capacity=2,
    )

    ctx_a1 = _make_ctx("How do I reverse a linked list in Python?", project_id="tenant-a")
    ctx_a2 = _make_ctx("How can I reverse a linked list in Python?", project_id="tenant-a")
    ctx_b = _make_ctx("How do I reverse a linked list in Python?", project_id="tenant-b")
    ctx_unrelated = _make_ctx("Quantum chromodynamics lattice gauge action", project_id="tenant-a")

    await index.store(ctx_a1, _make_response("Use iterative prev/curr pointers."))
    # Trigger dynamic index resize (> initial_capacity=2)
    await index.store(
        _make_ctx("What is Redis Lua scripting?", project_id="tenant-a"),
        _make_response("Atomic scripts."),
    )
    await index.store(
        _make_ctx("Explain FastAPI dependency injection", project_id="tenant-a"),
        _make_response("Depends()."),
    )

    hit = await index.lookup(ctx_a2)
    assert hit.cache_hit is True
    assert hit.cache_tier == "semantic"
    assert hit.similarity_score is not None and hit.similarity_score >= 0.80
    assert hit.cached_response is not None
    assert hit.cached_response.choices[0].message.content == "Use iterative prev/curr pointers."

    # Tenant B must NEVER receive Tenant A's cached completion
    miss_b = await index.lookup(ctx_b)
    assert miss_b.cache_hit is False

    # Unrelated prompt must miss
    miss_unrelated = await index.lookup(ctx_unrelated)
    assert miss_unrelated.cache_hit is False


async def test_vector_index_p95_lookup_latency_under_45ms() -> None:
    """NFR-01: Tier-2 HNSW semantic lookup p95 latency stays strictly below 45ms."""

    def _fast_encoder(text: str) -> np.ndarray:
        vec = np.zeros(64, dtype=np.float32)
        for i, ch in enumerate(text.encode("utf-8")):
            vec[(ch + i) % 64] += 1.0
        return vec

    index = SemanticVectorIndex(
        intent_verifier=_AllowAllIntentVerifier(),
        similarity_threshold=0.85,
        encoder=_fast_encoder,
        embedding_dim=64,
        initial_capacity=256,
    )

    for i in range(100):
        ctx = _make_ctx(f"Sample cached technical query number {i}", project_id="bench-tenant")
        await index.store(ctx, _make_response(f"Answer {i}"))

    latencies_ms: list[float] = []
    for i in range(50):
        query_ctx = _make_ctx(f"Sample cached technical query number {i % 100}", project_id="bench-tenant")
        start = time.perf_counter()
        result = await index.lookup(query_ctx)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        latencies_ms.append(elapsed_ms)
        assert result.cache_hit is True

    latencies_ms.sort()
    p95 = latencies_ms[int(0.95 * len(latencies_ms)) - 1]
    assert p95 < 45.0, f"Expected p95 < 45ms, got {p95:.2f}ms"


async def test_vector_index_respects_intent_verifier_rejection() -> None:
    class _RejectIntent(IntentVerifier):
        async def verify(
            self,
            ctx: GatewayContext,
            candidate_prompt: str,
            similarity_score: float,
        ) -> tuple[bool, float]:
            _ = (ctx, candidate_prompt)
            return False, similarity_score

    index = SemanticVectorIndex(intent_verifier=_RejectIntent(), similarity_threshold=0.50)
    ctx: Any = _make_ctx("Delete inactive users", project_id="proj-1")
    await index.store(ctx, _make_response("DELETE FROM users"))
    res = await index.lookup(_make_ctx("Do not delete inactive users", project_id="proj-1"))
    assert res.cache_hit is False
