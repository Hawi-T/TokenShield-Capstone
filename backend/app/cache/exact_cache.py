"""Tier-1 Redis Exact Cache (Sub-Group 2, FR-CACHE-01, FR-CACHE-04)."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError
from redis.exceptions import RedisError

from app.schemas.gateway import ChatCompletionResponse, GatewayContext

logger = logging.getLogger(__name__)


class ExactCache:
    """Tenant-scoped SHA-256 exact prompt cache backed by Redis (FR-CACHE-01)."""

    def __init__(
        self,
        ttl_seconds: int = 3600,
        redis_client: Any | None = None,
        use_memory_fallback: bool = False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be >= 1")
        self.ttl_seconds = ttl_seconds
        self.redis_client = redis_client
        self.use_memory_fallback = use_memory_fallback
        self._clock = clock
        self._lock = threading.Lock()
        self._memory_store: dict[str, tuple[str, float]] = {}

    @staticmethod
    def build_cache_key(ctx: GatewayContext) -> str:
        """Compute deterministic tenant-scoped cache key."""
        tenant = ctx.project_id or "global"
        raw = f"{tenant}|{ctx.request.model}|{ctx.request.temperature}|{ctx.prompt_text}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"ts:exact:{tenant}:{digest}"

    async def lookup(self, ctx: GatewayContext) -> GatewayContext:
        """Look up a tenant-scoped exact cached response in Redis (or optional memory fallback)."""
        key = self.build_cache_key(ctx)
        raw_payload: str | bytes | None = None

        if self.redis_client is not None:
            try:
                raw_payload = await self.redis_client.get(key)
            except (RedisError, OSError) as exc:
                logger.warning("ExactCache Redis lookup failed (%s): %s", key, exc)
                if not self.use_memory_fallback:
                    return ctx
        elif not self.use_memory_fallback:
            return ctx

        if raw_payload is None and self.use_memory_fallback:
            raw_payload = self._memory_get(key)

        if raw_payload is None:
            return ctx

        if isinstance(raw_payload, bytes):
            raw_payload = raw_payload.decode("utf-8")

        try:
            cached = ChatCompletionResponse.model_validate_json(raw_payload)
        except ValidationError as exc:
            logger.warning("Corrupt ExactCache entry ignored (%s): %s", key, exc)
            return ctx

        return ctx.model_copy(
            update={
                "cache_hit": True,
                "cache_tier": "exact",
                "similarity_score": 1.0,
                "cached_response": cached,
            }
        )

    async def store(self, ctx: GatewayContext, response: ChatCompletionResponse) -> None:
        """Store a verified completion response in Tier-1 exact cache with TTL."""
        if ctx.blocked_reason is not None or response.tokenshield_meta.blocked_reason is not None:
            return

        key = self.build_cache_key(ctx)
        payload = response.model_dump_json()

        if self.redis_client is not None:
            try:
                await self.redis_client.set(key, payload, ex=self.ttl_seconds)
            except (RedisError, OSError) as exc:
                logger.warning("ExactCache Redis store failed (%s): %s", key, exc)
                if self.use_memory_fallback:
                    self._memory_set(key, payload)
        elif self.use_memory_fallback:
            self._memory_set(key, payload)

    def _memory_get(self, key: str) -> str | None:
        with self._lock:
            item = self._memory_store.get(key)
            if item is None:
                return None
            payload, expires_at = item
            if self._clock() >= expires_at:
                del self._memory_store[key]
                return None
            return payload

    def _memory_set(self, key: str, payload: str) -> None:
        with self._lock:
            self._memory_store[key] = (payload, self._clock() + self.ttl_seconds)


__all__ = ["ExactCache"]
