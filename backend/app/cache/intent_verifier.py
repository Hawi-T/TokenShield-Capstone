"""Intent Verification Gate for Semantic Cache Candidates (Sub-Group 2)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class IntentVerifier:
    """Validates logical/intent equivalence to prevent cache false positives (FR-CACHE-03, NFR-02)."""

    async def verify(
        self,
        ctx: GatewayContext,
        candidate_prompt: str,
        similarity_score: float,
    ) -> tuple[bool, float]:
        """Verify whether `candidate_prompt` shares the exact user intent of `ctx.prompt_text`.

        Walking Skeleton stub: returns `(False, similarity_score)` until implemented.
        """
        _ = (ctx, candidate_prompt)
        return False, similarity_score
