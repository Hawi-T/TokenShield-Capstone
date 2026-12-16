"""Per-provider 3-state Circuit Breaker with transition audit trail (Sub-Group 3, FR-RES-02)."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.saas.database import DatabaseManager

logger = logging.getLogger(__name__)

# Only provider-side distress signals trip the breaker: HTTP 429 and 5xx/timeouts
# (recorded by callers as status >= 500). Other 4xx responses are caller faults
# and must never count toward opening the circuit.
def _is_provider_failure(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


class CircuitState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Per-provider 3-state circuit breaker (FR-RES-02).

    State machine per `provider_name`:

    - ``CLOSED``: requests flow; consecutive provider failures (429/5xx/timeout)
      are counted. Reaching ``failure_threshold`` transitions to ``OPEN``.
    - ``OPEN``: all requests are rejected so the gateway fails over to healthy
      providers. After ``recovery_seconds`` elapse the next ``allow_request``
      lazily transitions to ``HALF_OPEN`` and admits a single probe.
    - ``HALF_OPEN``: exactly one probe request is in flight. A success closes the
      circuit (``CLOSED``); any provider failure re-opens it (``OPEN``) and
      restarts the recovery window.

    Every transition is appended to ``circuit_breaker_events`` when a
    ``db_manager`` is supplied; persistence failures degrade gracefully to logs
    so the breaker never blocks the request path.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_seconds: int = 30,
        db_manager: DatabaseManager | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._db_manager = db_manager
        self._clock = clock
        self._lock = asyncio.Lock()
        self._states: dict[str, CircuitState] = {}
        self._failure_counts: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}
        self._half_open_probes: set[str] = set()

    async def get_state(self, provider_name: str) -> CircuitState:
        """Return current circuit state, lazily promoting OPEN -> HALF_OPEN."""
        async with self._lock:
            return await self._refresh_state(provider_name)

    async def allow_request(self, provider_name: str) -> bool:
        """Return True if a request may be dispatched to `provider_name`.

        CLOSED always allows. OPEN allows nothing until the recovery window
        elapses, then admits exactly one HALF_OPEN probe at a time.
        """
        async with self._lock:
            state = await self._refresh_state(provider_name)
            if state is CircuitState.CLOSED:
                return True
            if state is CircuitState.HALF_OPEN:
                if provider_name in self._half_open_probes:
                    return False
                self._half_open_probes.add(provider_name)
                return True
            return False

    async def record_success(self, provider_name: str) -> None:
        """Record a successful upstream provider call (closes the circuit)."""
        async with self._lock:
            previous = self._states.get(provider_name, CircuitState.CLOSED)
            self._failure_counts[provider_name] = 0
            self._half_open_probes.discard(provider_name)
            if previous is CircuitState.OPEN:
                # Stale success recorded after the circuit reopened; keep OPEN.
                return
            if previous is CircuitState.HALF_OPEN:
                await self._transition(
                    provider_name,
                    previous,
                    CircuitState.CLOSED,
                    reason="half_open_probe_succeeded",
                )
            else:
                self._states[provider_name] = CircuitState.CLOSED

    async def record_failure(self, provider_name: str, status_code: int) -> None:
        """Record an upstream provider failure (HTTP 429/5xx or timeout as 5xx)."""
        if not _is_provider_failure(status_code):
            return
        async with self._lock:
            state = await self._refresh_state(provider_name)
            if state is CircuitState.OPEN:
                return
            if state is CircuitState.HALF_OPEN:
                self._half_open_probes.discard(provider_name)
                self._opened_at[provider_name] = self._clock()
                await self._transition(
                    provider_name,
                    state,
                    CircuitState.OPEN,
                    failure_count=self.failure_threshold,
                    reason=f"half_open_probe_failed_status_{status_code}",
                )
                return

            count = self._failure_counts.get(provider_name, 0) + 1
            self._failure_counts[provider_name] = count
            if count >= self.failure_threshold:
                self._opened_at[provider_name] = self._clock()
                await self._transition(
                    provider_name,
                    state,
                    CircuitState.OPEN,
                    failure_count=count,
                    reason=f"failure_threshold_reached_count_{count}",
                )

    async def _refresh_state(self, provider_name: str) -> CircuitState:
        """Return the effective state, promoting OPEN -> HALF_OPEN after recovery."""
        state = self._states.get(provider_name, CircuitState.CLOSED)
        if state is not CircuitState.OPEN:
            return state
        opened_at = self._opened_at.get(provider_name)
        if opened_at is None or self._clock() - opened_at < self.recovery_seconds:
            return CircuitState.OPEN
        await self._transition(
            provider_name,
            CircuitState.OPEN,
            CircuitState.HALF_OPEN,
            reason="recovery_window_elapsed",
        )
        return CircuitState.HALF_OPEN

    async def _transition(
        self,
        provider_name: str,
        previous: CircuitState,
        new_state: CircuitState,
        *,
        failure_count: int | None = None,
        reason: str,
    ) -> None:
        """Apply a state transition and persist a CircuitBreakerEvent audit row."""
        self._states[provider_name] = new_state
        count = self._failure_counts.get(provider_name, 0) if failure_count is None else failure_count
        logger.info(
            "circuit_breaker_transition provider=%s %s -> %s reason=%s failures=%d",
            provider_name,
            previous,
            new_state,
            reason,
            count,
        )
        await self._persist_event(provider_name, previous, new_state, count, reason)

    async def _persist_event(
        self,
        provider_name: str,
        previous: CircuitState,
        new_state: CircuitState,
        failure_count: int,
        reason: str,
    ) -> None:
        """Best-effort audit write; never raises into the request path."""
        manager = self._db_manager
        if manager is None:
            return
        try:
            from app.saas.models import CircuitBreakerEvent

            async with manager.session_factory() as session:
                session.add(
                    CircuitBreakerEvent(
                        project_id=None,
                        provider_name=provider_name,
                        previous_state=str(previous),
                        new_state=str(new_state),
                        failure_count=failure_count,
                        reason=reason[:256],
                    )
                )
                await session.commit()
        except Exception as exc:  # pragma: no cover - depends on live DB
            logger.debug("CircuitBreakerEvent persistence skipped: %s", exc)


__all__ = ["CircuitBreaker", "CircuitState"]
