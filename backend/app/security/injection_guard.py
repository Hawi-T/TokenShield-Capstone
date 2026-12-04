"""Prompt Injection Guardrail Interface (Sub-Group 4)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class InjectionGuard:
    """Detects prompt-injection and jailbreak attempts before cache/LLM execution (FR-SEC-03)."""

    async def inspect(self, ctx: GatewayContext) -> GatewayContext:
        """Inspect sanitized messages for prompt injection risk.

        Walking Skeleton stub: passes requests through with `blocked_reason=None`.
        Sub-Group 4 will raise HTTP 400/403 or set `blocked_reason` on detected attacks.
        """
        return ctx
