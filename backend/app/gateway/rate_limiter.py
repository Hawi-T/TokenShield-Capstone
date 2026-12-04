"""Atomic Redis Token-Bucket Rate Limiter Interface (Sub-Group 1)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class TokenBucketRateLimiter:
    """Enforces atomic per-project rate limits using Redis Lua scripts (FR-GW-02, NFR-03)."""

    def __init__(self, capacity: int = 60, refill_per_sec: float = 1.0) -> None:
        self.capacity = capacity
        self.refill_per_sec = refill_per_sec

    async def consume(self, ctx: GatewayContext, tokens: int = 1) -> GatewayContext:
        """Attempt to consume `tokens` from the tenant's token bucket.

        Walking Skeleton stub: permits request and records remaining capacity.
        Sub-Group 1 will replace with an atomic Redis `EVALSHA` Lua token bucket.
        """
        remaining = max(0, self.capacity - tokens)
        return ctx.model_copy(update={"rate_limit_remaining": remaining})
