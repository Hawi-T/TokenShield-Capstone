"""Tier-1 Redis Exact Cache Interface (Sub-Group 2)."""

from __future__ import annotations

import hashlib

from app.schemas.gateway import ChatCompletionResponse, GatewayContext


class ExactCache:
    """Tenant-scoped SHA-256 exact prompt cache backed by Redis (FR-CACHE-01)."""

    def __init__(self, ttl_seconds: int = 3600) -> None:
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def build_cache_key(ctx: GatewayContext) -> str:
        """Compute deterministic tenant-scoped cache key."""
        tenant = ctx.project_id or "global"
        raw = f"{tenant}|{ctx.request.model}|{ctx.request.temperature}|{ctx.prompt_text}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"ts:exact:{tenant}:{digest}"

    async def lookup(self, ctx: GatewayContext) -> GatewayContext:
        """Look up an exact cached response.

        Walking Skeleton stub: returns a cache miss (`cache_hit=False`).
        """
        _ = self.build_cache_key(ctx)
        return ctx

    async def store(self, ctx: GatewayContext, response: ChatCompletionResponse) -> None:
        """Store a verified completion response in Tier-1 exact cache (no-op in stub)."""
        _ = (ctx, response)
