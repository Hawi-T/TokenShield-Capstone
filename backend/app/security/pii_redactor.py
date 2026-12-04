"""PII Redaction Pre-Processor Interface (Sub-Group 4)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class PIIRedactor:
    """Scans and masks sensitive PII entities before caching or upstream calls (FR-SEC-02)."""

    async def redact(self, ctx: GatewayContext) -> GatewayContext:
        """Return updated GatewayContext with `sanitized_messages` and `redacted_entities`.

        Walking Skeleton stub: passes messages through unchanged while preserving
        the normalized `prompt_text` contract.
        """
        sanitized = ctx.sanitized_messages or ctx.request.messages
        prompt_text = "\n".join(f"{m.role}: {m.content}" for m in sanitized)
        return ctx.model_copy(
            update={
                "sanitized_messages": sanitized,
                "redacted_entities": ctx.redacted_entities,
                "prompt_text": prompt_text,
            }
        )
