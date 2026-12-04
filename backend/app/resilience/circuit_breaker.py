"""3-State Provider Circuit Breaker Interface (Sub-Group 3)."""

from __future__ import annotations

from enum import StrEnum


class CircuitState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Per-provider 3-state circuit breaker (FR-RES-02)."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_seconds: int = 30,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._states: dict[str, CircuitState] = {}

    async def get_state(self, provider_name: str) -> CircuitState:
        """Return current circuit state for a provider."""
        return self._states.get(provider_name, CircuitState.CLOSED)

    async def allow_request(self, provider_name: str) -> bool:
        """Return True if requests may be dispatched to `provider_name`.

        Walking Skeleton stub: always allows requests (CLOSED).
        """
        state = await self.get_state(provider_name)
        return state != CircuitState.OPEN

    async def record_success(self, provider_name: str) -> None:
        """Record a successful upstream provider call."""
        self._states[provider_name] = CircuitState.CLOSED

    async def record_failure(self, provider_name: str, status_code: int) -> None:
        """Record an upstream provider failure (429/5xx/timeout)."""
        _ = (provider_name, status_code)
