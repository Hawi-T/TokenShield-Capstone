"""Unit and concurrency tests for TokenBucketRateLimiter (FR-GW-02, NFR-03)."""

from __future__ import annotations

import asyncio
import hashlib
import math
from concurrent.futures import ThreadPoolExecutor

import pytest
from app.gateway.rate_limiter import TOKEN_BUCKET_LUA, TokenBucketRateLimiter
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import NoScriptError


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _FakePool:
    def __init__(self, max_connections: int = 10) -> None:
        self.max_connections = max_connections
        self.in_flight = 0
        self.peak_in_flight = 0


class FakeAtomicRedis:
    """In-memory async Redis stub implementing script_load + evalsha + NoScriptError."""

    def __init__(self, clock: FakeClock | None = None, max_connections: int = 10) -> None:
        self.clock = clock or FakeClock()
        self.connection_pool = _FakePool(max_connections=max_connections)
        self.scripts: dict[str, str] = {}
        self.buckets: dict[str, tuple[float, float]] = {}
        self.evalsha_calls = 0
        self.script_load_calls = 0
        self.drop_next_script = False

    async def script_load(self, script: str) -> str:
        self.script_load_calls += 1
        sha = hashlib.sha1(script.encode()).hexdigest()  # noqa: S324
        self.scripts[sha] = script
        return sha

    async def evalsha(self, sha: str, numkeys: int, *args: str) -> list[int]:
        self.connection_pool.in_flight += 1
        self.connection_pool.peak_in_flight = max(
            self.connection_pool.peak_in_flight, self.connection_pool.in_flight
        )
        try:
            await asyncio.sleep(0)
            self.evalsha_calls += 1
            if self.drop_next_script:
                self.drop_next_script = False
                self.scripts.pop(sha, None)
            if sha not in self.scripts:
                raise NoScriptError("NOSCRIPT No matching script")

            assert numkeys == 1
            key = args[0]
            capacity = int(args[1])
            refill_per_sec = float(args[2])
            requested = int(args[3])

            now = self.clock()
            tokens, last_refill = self.buckets.get(key, (float(capacity), now))
            elapsed = max(0.0, now - last_refill)
            tokens = min(float(capacity), tokens + elapsed * refill_per_sec)

            if tokens >= requested:
                tokens -= requested
                allowed = 1
                retry_after_ms = 0
            else:
                allowed = 0
                deficit = requested - tokens
                retry_after_ms = (
                    math.ceil((deficit / refill_per_sec) * 1000) if refill_per_sec > 0 else 60000
                )

            self.buckets[key] = (tokens, now)
            return [allowed, math.floor(tokens), retry_after_ms]
        finally:
            self.connection_pool.in_flight -= 1


def _make_ctx(project_id: str | None = "proj-1", api_key_id: str | None = "key-1") -> GatewayContext:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=(ChatMessage(role="user", content="rate limit test"),),
        temperature=0.0,
    )
    return GatewayContext.from_request(req).model_copy(
        update={"project_id": project_id, "api_key_id": api_key_id}
    )


def test_rate_limiter_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError):
        TokenBucketRateLimiter(capacity=0)
    with pytest.raises(ValueError):
        TokenBucketRateLimiter(capacity=10, refill_per_sec=-1.0)


async def test_rate_limiter_rejects_non_positive_tokens() -> None:
    limiter = TokenBucketRateLimiter(capacity=5, refill_per_sec=1.0)
    with pytest.raises(ValueError):
        await limiter.consume(_make_ctx(), tokens=0)


async def test_memory_bucket_exhausts_and_refills() -> None:
    clock = FakeClock()
    limiter = TokenBucketRateLimiter(capacity=3, refill_per_sec=0.5, clock=clock)
    ctx = _make_ctx()

    for expected_remaining in (2, 1, 0):
        res = await limiter.consume(ctx)
        assert res.blocked_reason is None
        assert res.rate_limit_remaining == expected_remaining

    blocked = await limiter.consume(ctx)
    assert blocked.blocked_reason == "rate_limit_exceeded"
    assert blocked.rate_limit_remaining == 0
    assert blocked.debug_notes["retry_after_seconds"] == 2

    # Advance 2 seconds -> refills 1 token (0.5/s * 2s).
    clock.advance(2.0)
    recovered = await limiter.consume(ctx)
    assert recovered.blocked_reason is None
    assert recovered.rate_limit_remaining == 0


async def test_buckets_are_isolated_per_project_and_api_key() -> None:
    clock = FakeClock()
    limiter = TokenBucketRateLimiter(capacity=1, refill_per_sec=0.0, clock=clock)

    ctx_a = _make_ctx(project_id="proj-a", api_key_id="key-1")
    ctx_b = _make_ctx(project_id="proj-b", api_key_id="key-1")
    ctx_a2 = _make_ctx(project_id="proj-a", api_key_id="key-2")

    assert (await limiter.consume(ctx_a)).blocked_reason is None
    assert (await limiter.consume(ctx_a)).blocked_reason == "rate_limit_exceeded"
    assert (await limiter.consume(ctx_b)).blocked_reason is None
    assert (await limiter.consume(ctx_a2)).blocked_reason is None


async def test_redis_evalsha_and_noscript_reload() -> None:
    clock = FakeClock()
    redis = FakeAtomicRedis(clock=clock)
    limiter = TokenBucketRateLimiter(capacity=2, refill_per_sec=1.0, redis_client=redis)
    ctx = _make_ctx()

    r1 = await limiter.consume(ctx)
    assert r1.blocked_reason is None
    assert r1.rate_limit_remaining == 1
    assert redis.script_load_calls == 1

    # Simulate Redis script cache flush (NOSCRIPT) -> automatic reload & retry.
    redis.drop_next_script = True
    r2 = await limiter.consume(ctx)
    assert r2.blocked_reason is None
    assert r2.rate_limit_remaining == 0
    assert redis.script_load_calls == 2

    r3 = await limiter.consume(ctx)
    assert r3.blocked_reason == "rate_limit_exceeded"
    assert r3.debug_notes["retry_after_seconds"] == 1
    assert "redis.call('TIME')" in TOKEN_BUCKET_LUA


async def test_redis_error_fallback_and_strict_mode() -> None:
    class BrokenRedis:
        async def script_load(self, script: str) -> str:
            raise RedisConnectionError("redis down")

        async def evalsha(self, *args: object) -> list[int]:
            raise RedisConnectionError("redis down")

    limiter_open = TokenBucketRateLimiter(
        capacity=1, refill_per_sec=0.0, redis_client=BrokenRedis(), fail_open_to_memory=True
    )
    assert (await limiter_open.consume(_make_ctx())).blocked_reason is None
    assert (await limiter_open.consume(_make_ctx())).blocked_reason == "rate_limit_exceeded"

    limiter_strict = TokenBucketRateLimiter(
        capacity=1, refill_per_sec=0.0, redis_client=BrokenRedis(), fail_open_to_memory=False
    )
    with pytest.raises(RedisConnectionError):
        await limiter_strict.consume(_make_ctx())


async def test_zero_leaked_tokens_under_200_concurrent_coroutines() -> None:
    """NFR-03: 200 concurrent coroutines against capacity=25 must allow exactly 25 requests."""
    clock = FakeClock()
    limiter = TokenBucketRateLimiter(capacity=25, refill_per_sec=0.0, clock=clock)
    ctx = _make_ctx(project_id="burst-proj", api_key_id="burst-key")

    results = await asyncio.gather(*(limiter.consume(ctx) for _ in range(200)))
    allowed = [r for r in results if r.blocked_reason is None]
    blocked = [r for r in results if r.blocked_reason == "rate_limit_exceeded"]

    assert len(allowed) == 25
    assert len(blocked) == 175


async def test_redis_pool_semaphore_prevents_stampede_under_200_coroutines() -> None:
    """200 concurrent Redis calls respect pool max_connections and leak 0 tokens."""
    redis = FakeAtomicRedis(max_connections=10)
    limiter = TokenBucketRateLimiter(
        capacity=25, refill_per_sec=0.0, redis_client=redis, fail_open_to_memory=False
    )
    ctx = _make_ctx(project_id="redis-burst", api_key_id="redis-key")

    results = await asyncio.gather(*(limiter.consume(ctx) for _ in range(200)))
    assert sum(1 for r in results if r.blocked_reason is None) == 25
    assert sum(1 for r in results if r.blocked_reason == "rate_limit_exceeded") == 175
    assert redis.script_load_calls == 1
    assert redis.connection_pool.peak_in_flight <= 10


def test_zero_leaked_tokens_under_200_concurrent_threads() -> None:
    """NFR-03: 200 concurrent OS threads against capacity=25 must allow exactly 25 requests."""
    clock = FakeClock()
    limiter = TokenBucketRateLimiter(capacity=25, refill_per_sec=0.0, clock=clock)
    ctx = _make_ctx(project_id="thread-proj", api_key_id="thread-key")

    def _worker(_idx: int) -> str | None:
        return asyncio.run(limiter.consume(ctx)).blocked_reason

    with ThreadPoolExecutor(max_workers=200) as pool:
        outcomes = list(pool.map(_worker, range(200)))

    assert outcomes.count(None) == 25
    assert outcomes.count("rate_limit_exceeded") == 175
