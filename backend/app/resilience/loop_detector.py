"""Agentic Semantic Loop Detector Interface (Sub-Group 3)."""

from __future__ import annotations

from app.schemas.gateway import GatewayContext


class SemanticLoopDetector:
    """Detects infinite or repetitive agentic prompt loops per session_id (FR-RES-01)."""

    def __init__(self, window_size: int = 5) -> None:
        self.window_size = window_size

    async def check(self, ctx: GatewayContext) -> GatewayContext:
        """Inspect rolling session prompt window for repetitive semantic loops.

        Walking Skeleton stub: passes through with `loop_detected=False`.
        """
        return ctx
