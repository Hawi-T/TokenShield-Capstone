"""Cost-Anomaly & Monthly Budget Circuit Breaker Interface (Sub-Group 3)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class CostAnomalyDetector:
    """Evaluates project spend velocity and monthly budget caps before LLM dispatch (FR-RES-03)."""

    async def check_budget(self, ctx: GatewayContext) -> GatewayContext:
        """Verify project has remaining budget and no anomalous spend spike.

        Walking Skeleton stub: passes through with `blocked_reason=None`.
        """
        return ctx
