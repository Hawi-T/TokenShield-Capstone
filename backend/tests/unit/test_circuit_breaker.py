"""Unit tests for the per-provider 3-state CircuitBreaker (FR-RES-02)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from app.resilience.circuit_breaker import CircuitBreaker, CircuitState
from app.saas.models import CircuitBreakerEvent


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def breaker(clock: FakeClock) -> CircuitBreaker:
    return CircuitBreaker(failure_threshold=3, recovery_seconds=30, clock=clock)


async def test_unknown_provider_starts_closed(breaker: CircuitBreaker) -> None:
    assert await breaker.get_state("openai") is CircuitState.CLOSED
    assert await breaker.allow_request("openai") is True


async def test_failures_below_threshold_keep_circuit_closed(breaker: CircuitBreaker) -> None:
    for _ in range(2):
        await breaker.record_failure("openai", 500)
    assert await breaker.get_state("openai") is CircuitState.CLOSED
    assert await breaker.allow_request("openai") is True


async def test_threshold_reached_opens_circuit(breaker: CircuitBreaker) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)
    assert await breaker.get_state("openai") is CircuitState.OPEN
    assert await breaker.allow_request("openai") is False


@pytest.mark.parametrize("status_code", [429, 500, 502, 503, 504])
async def test_provider_distress_statuses_count_toward_threshold(
    breaker: CircuitBreaker, status_code: int
) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", status_code)
    assert await breaker.get_state("openai") is CircuitState.OPEN


@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 422])
async def test_client_errors_never_open_circuit(breaker: CircuitBreaker, status_code: int) -> None:
    for _ in range(10):
        await breaker.record_failure("openai", status_code)
    assert await breaker.get_state("openai") is CircuitState.CLOSED
    assert await breaker.allow_request("openai") is True


async def test_success_resets_failure_count(breaker: CircuitBreaker) -> None:
    await breaker.record_failure("openai", 429)
    await breaker.record_failure("openai", 429)
    await breaker.record_success("openai")
    await breaker.record_failure("openai", 429)
    await breaker.record_failure("openai", 429)
    assert await breaker.get_state("openai") is CircuitState.CLOSED


async def test_open_circuit_blocks_until_recovery_window_elapses(
    breaker: CircuitBreaker, clock: FakeClock
) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)

    clock.advance(29.9)
    assert await breaker.get_state("openai") is CircuitState.OPEN
    assert await breaker.allow_request("openai") is False

    clock.advance(0.2)
    assert await breaker.get_state("openai") is CircuitState.HALF_OPEN


async def test_half_open_admits_exactly_one_probe(breaker: CircuitBreaker, clock: FakeClock) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)
    clock.advance(30)

    assert await breaker.allow_request("openai") is True
    assert await breaker.allow_request("openai") is False


async def test_half_open_probe_success_closes_circuit(breaker: CircuitBreaker, clock: FakeClock) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)
    clock.advance(30)
    assert await breaker.allow_request("openai") is True

    await breaker.record_success("openai")
    assert await breaker.get_state("openai") is CircuitState.CLOSED
    assert await breaker.allow_request("openai") is True

    # Failure budget is fully reset after recovery.
    await breaker.record_failure("openai", 500)
    await breaker.record_failure("openai", 500)
    assert await breaker.get_state("openai") is CircuitState.CLOSED


async def test_half_open_probe_failure_reopens_circuit(breaker: CircuitBreaker, clock: FakeClock) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)
    clock.advance(30)
    assert await breaker.allow_request("openai") is True

    await breaker.record_failure("openai", 429)
    assert await breaker.get_state("openai") is CircuitState.OPEN
    assert await breaker.allow_request("openai") is False

    # Recovery window restarts from the probe failure.
    clock.advance(29)
    assert await breaker.get_state("openai") is CircuitState.OPEN
    clock.advance(2)
    assert await breaker.get_state("openai") is CircuitState.HALF_OPEN


async def test_circuits_are_independent_per_provider(breaker: CircuitBreaker) -> None:
    for _ in range(3):
        await breaker.record_failure("openai", 500)
    assert await breaker.get_state("openai") is CircuitState.OPEN
    assert await breaker.get_state("anthropic") is CircuitState.CLOSED
    assert await breaker.allow_request("anthropic") is True


async def test_transitions_persist_circuit_breaker_events() -> None:
    session = MagicMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session_ctx = MagicMock()
    session_ctx.__aenter__ = AsyncMock(return_value=session)
    session_ctx.__aexit__ = AsyncMock(return_value=False)

    db_manager = MagicMock()
    db_manager.session_factory = MagicMock(return_value=session_ctx)

    breaker = CircuitBreaker(failure_threshold=1, recovery_seconds=0, db_manager=db_manager)
    await breaker.record_failure("openai", 500)

    added = [call.args[0] for call in session.add.call_args_list]
    assert len(added) == 1
    event = added[0]
    assert isinstance(event, CircuitBreakerEvent)
    assert event.provider_name == "openai"
    assert event.previous_state == "CLOSED"
    assert event.new_state == "OPEN"
    assert event.failure_count == 1
    session.commit.assert_awaited()


async def test_db_failure_does_not_break_state_machine() -> None:
    db_manager = MagicMock()
    db_manager.session_factory = MagicMock(side_effect=RuntimeError("db down"))

    breaker = CircuitBreaker(failure_threshold=1, recovery_seconds=60, db_manager=db_manager)
    await breaker.record_failure("openai", 500)
    assert await breaker.get_state("openai") is CircuitState.OPEN
