"""Atomic Redis Token-Bucket Rate Limiter (Sub-Group 1, FR-GW-02, NFR-03)."""

from __future__ import annotations

import asyncio
import logging
import math
import threading
import time
from collections.abc import Callable
from typing import Any
from weakref import WeakKeyDictionary

from redis.exceptions import NoScriptError, RedisError

from app.schemas.gateway import GatewayContext

logger = logging.getLogger(__name__)

# Atomic Redis Lua token bucket using server-side Redis TIME.
# KEYS[1] = ts:ratelimit:<project_id>:<api_key_id>
# ARGV[1] = capacity (int)
# ARGV[2] = refill_per_sec (float)
# ARGV[3] = requested_tokens (int)
# Returns: {allowed (0|1), remaining_tokens (int), retry_after_ms (int)}
TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_per_sec = tonumber(ARGV[2])
local requested = tonumber(ARGV[3])

local t = redis.call('TIME')
local now_ms = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill_ms')
local tokens = tonumber(bucket[1])
local last_refill_ms = tonumber(bucket[2])

if tokens == nil or last_refill_ms == nil then
    tokens = capacity
    last_refill_ms = now_ms
else
    local elapsed_ms = math.max(0, now_ms - last_refill_ms)
    local refilled = (elapsed_ms / 1000.0) * refill_per_sec
    tokens = math.min(capacity, tokens + refilled)
    last_refill_ms = now_ms
end

local allowed = 0
local retry_after_ms = 0
if tokens >= requested then
    tokens = tokens - requested
    allowed = 1
else
    local deficit = requested - tokens
    if refill_per_sec > 0 then
        retry_after_ms = math.ceil((deficit / refill_per_sec) * 1000)
    else
        retry_after_ms = 60000
    end
end

redis.call('HSET', key, 'tokens', tostring(tokens), 'last_refill_ms', tostring(last_refill_ms))
local ttl_sec = math.max(60, math.ceil(capacity / math.max(refill_per_sec, 0.001)) * 2)
redis.call('EXPIRE', key, ttl_sec)

return {allowed, math.floor(tokens), retry_after_ms}
""".strip()


class TokenBucketRateLimiter:
    """Enforces atomic per-project/API-key rate limits via Redis Lua EVALSHA (FR-GW-02, NFR-03)."""

    def __init__(
        self,
        capacity: int = 60,
        refill_per_sec: float = 1.0,
        redis_client: Any | None = None,
        clock: Callable[[], float] = time.monotonic,
        fail_open_to_memory: bool = True,
    ) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        if refill_per_sec < 0.0:
            raise ValueError("refill_per_sec must be >= 0")

        self.capacity = capacity
        self.refill_per_sec = refill_per_sec
        self.redis_client = redis_client
        self._clock = clock
        self._fail_open_to_memory = fail_open_to_memory

        self._script_sha: str | None = None
        self._loop_locks: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            WeakKeyDictionary()
        )
        self._loop_semaphores: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
            WeakKeyDictionary()
        )
        self._local_lock = threading.Lock()
        self._local_buckets: dict[str, tuple[float, float]] = {}

    @staticmethod
    def build_bucket_key(ctx: GatewayContext) -> str:
        """Build deterministic Redis key scoped by project and API key."""
        project_scope = ctx.project_id or "global"
        key_scope = ctx.api_key_id or "default"
        return f"ts:ratelimit:{project_scope}:{key_scope}"

    async def consume(self, ctx: GatewayContext, tokens: int = 1) -> GatewayContext:
        """Atomically consume `tokens` from the tenant's token bucket.

        When the bucket has insufficient tokens, returns an immutable updated
        `GatewayContext` with `blocked_reason="rate_limit_exceeded"` and
        `debug_notes["retry_after_seconds"]` populated.
        """
        if tokens < 1:
            raise ValueError("tokens must be >= 1")

        bucket_key = self.build_bucket_key(ctx)
        if self.redis_client is not None:
            try:
                allowed, remaining, retry_after_ms = await self._consume_redis(bucket_key, tokens)
            except (RedisError, OSError) as exc:
                if not self._fail_open_to_memory:
                    raise
                logger.warning("Redis rate limiter fallback to local bucket (%s): %s", bucket_key, exc)
                allowed, remaining, retry_after_ms = self._consume_memory(bucket_key, tokens)
        else:
            allowed, remaining, retry_after_ms = self._consume_memory(bucket_key, tokens)

        if allowed:
            return ctx.model_copy(update={"rate_limit_remaining": remaining})

        retry_after_seconds = max(1, math.ceil(retry_after_ms / 1000.0))
        return ctx.model_copy(
            update={
                "rate_limit_remaining": remaining,
                "blocked_reason": "rate_limit_exceeded",
                "debug_notes": {
                    **ctx.debug_notes,
                    "rate_limit_key": bucket_key,
                    "retry_after_seconds": retry_after_seconds,
                },
            }
        )

    def _get_redis_primitives(self) -> tuple[asyncio.Lock, asyncio.Semaphore | None]:
        loop = asyncio.get_running_loop()
        lock = self._loop_locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            self._loop_locks[loop] = lock

        sem = self._loop_semaphores.get(loop)
        if sem is None:
            max_conns = getattr(getattr(self.redis_client, "connection_pool", None), "max_connections", None)
            if isinstance(max_conns, int) and max_conns > 0:
                sem = asyncio.Semaphore(max_conns)
                self._loop_semaphores[loop] = sem
        return lock, sem

    async def _ensure_script_loaded(self, lock: asyncio.Lock, *, force: bool = False) -> str:
        assert self.redis_client is not None
        async with lock:
            if force or self._script_sha is None:
                self._script_sha = await self.redis_client.script_load(TOKEN_BUCKET_LUA)
            return self._script_sha

    async def _consume_redis(self, bucket_key: str, tokens: int) -> tuple[bool, int, int]:
        assert self.redis_client is not None
        lock, sem = self._get_redis_primitives()

        async def _execute() -> Any:
            sha = await self._ensure_script_loaded(lock)
            try:
                return await self.redis_client.evalsha(
                    sha,
                    1,
                    bucket_key,
                    str(self.capacity),
                    str(self.refill_per_sec),
                    str(tokens),
                )
            except NoScriptError:
                sha = await self._ensure_script_loaded(lock, force=True)
                return await self.redis_client.evalsha(
                    sha,
                    1,
                    bucket_key,
                    str(self.capacity),
                    str(self.refill_per_sec),
                    str(tokens),
                )

        if sem is not None:
            async with sem:
                raw = await _execute()
        else:
            raw = await _execute()

        allowed = bool(int(raw[0]))
        remaining = max(0, int(raw[1]))
        retry_after_ms = max(0, int(raw[2]))
        return allowed, remaining, retry_after_ms

    def _consume_memory(self, bucket_key: str, tokens: int) -> tuple[bool, int, int]:
        """Thread-safe in-memory token bucket mirror for unit tests and Redis fallback."""
        with self._local_lock:
            now = self._clock()
            current_tokens, last_refill = self._local_buckets.get(
                bucket_key,
                (float(self.capacity), now),
            )
            elapsed = max(0.0, now - last_refill)
            current_tokens = min(float(self.capacity), current_tokens + elapsed * self.refill_per_sec)

            if current_tokens >= tokens:
                current_tokens -= tokens
                self._local_buckets[bucket_key] = (current_tokens, now)
                return True, int(math.floor(current_tokens)), 0

            deficit = tokens - current_tokens
            retry_after_ms = (
                math.ceil((deficit / self.refill_per_sec) * 1000.0)
                if self.refill_per_sec > 0.0
                else 60000
            )
            self._local_buckets[bucket_key] = (current_tokens, now)
            return False, int(math.floor(current_tokens)), int(retry_after_ms)


__all__ = ["TOKEN_BUCKET_LUA", "TokenBucketRateLimiter"]
