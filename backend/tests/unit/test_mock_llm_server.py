"""Unit tests for the deterministic mock LLM server (mock_llm/server.py)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import httpx
import pytest

# Allow importing standalone mock_llm/server.py from monorepo root
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.gateway.providers import estimate_cost_usd  # noqa: E402
from mock_llm.server import MAX_LATENCY_MS, _resolve_latency_ms  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402

BODY = {
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "Hello deterministic world"}],
}


def _client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=mock_llm_app)
    return httpx.AsyncClient(transport=transport, base_url="http://mock")


async def test_health_ok() -> None:
    async with _client() as client:
        resp = await client.get("/health")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "mock_llm"}


async def test_completion_is_deterministic() -> None:
    async with _client() as client:
        first = await client.post("/v1/chat/completions", json=BODY)
        second = await client.post("/v1/chat/completions", json=BODY)

    first_data = first.json()
    second_data = second.json()
    assert first.status_code == 200
    assert first_data["id"] == second_data["id"]
    assert first_data["choices"] == second_data["choices"]
    assert first_data["usage"] == second_data["usage"]


async def test_different_prompt_gives_different_completion() -> None:
    other = {**BODY, "messages": [{"role": "user", "content": "A different question"}]}
    async with _client() as client:
        first = await client.post("/v1/chat/completions", json=BODY)
        second = await client.post("/v1/chat/completions", json=other)

    assert first.json()["id"] != second.json()["id"]


async def test_usage_totals_add_up() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", json=BODY)

    usage = resp.json()["usage"]
    assert usage["prompt_tokens"] > 0
    assert usage["completion_tokens"] > 0
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


@pytest.mark.parametrize(
    "mode,expected_status",
    [("429", 429), ("rate_limit", 429), ("500", 500), ("outage", 500)],
)
async def test_failure_modes_via_query_param(mode: str, expected_status: int) -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", params={"mode": mode}, json=BODY)

    assert resp.status_code == expected_status


@pytest.mark.parametrize(
    "mode,expected_status",
    [("429", 429), ("rate_limit", 429), ("500", 500), ("outage", 500)],
)
async def test_failure_modes_via_header(mode: str, expected_status: int) -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", headers={"X-Mock-Mode": mode}, json=BODY)

    assert resp.status_code == expected_status


async def test_rate_limit_response_has_retry_after_and_error_body() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", params={"mode": "429"}, json=BODY)

    assert resp.headers["retry-after"] == "5"
    assert resp.json()["detail"]["error"]["type"] == "rate_limit_exceeded"


async def test_header_mode_overrides_query_mode() -> None:
    async with _client() as client:
        resp = await client.post(
            "/v1/chat/completions",
            params={"mode": "500"},
            headers={"X-Mock-Mode": "429"},
            json=BODY,
        )

    assert resp.status_code == 429


async def test_latency_injection_via_query_param() -> None:
    async with _client() as client:
        start = time.perf_counter()
        resp = await client.post("/v1/chat/completions", params={"latency_ms": 50}, json=BODY)
        elapsed = time.perf_counter() - start

    assert resp.status_code == 200
    assert elapsed >= 0.04


async def test_latency_injection_via_header() -> None:
    async with _client() as client:
        start = time.perf_counter()
        resp = await client.post("/v1/chat/completions", headers={"X-Mock-Latency-Ms": "50"}, json=BODY)
        elapsed = time.perf_counter() - start

    assert resp.status_code == 200
    assert elapsed >= 0.04


async def test_latency_query_over_limit_is_rejected() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", params={"latency_ms": MAX_LATENCY_MS + 1}, json=BODY)

    assert resp.status_code == 422


def test_latency_header_is_capped() -> None:
    assert _resolve_latency_ms(None, "999999999") == MAX_LATENCY_MS
    assert _resolve_latency_ms(None, "-5") == 0
    assert _resolve_latency_ms(None, "not-a-number") == 0
    assert _resolve_latency_ms(25, None) == 25
    assert _resolve_latency_ms(None, None) == 0


async def test_max_tokens_truncates_completion() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", json={**BODY, "max_tokens": 3})

    data = resp.json()
    assert len(data["choices"][0]["message"]["content"].split()) == 3
    assert data["usage"]["completion_tokens"] <= 3
    assert data["choices"][0]["finish_reason"] == "length"


async def test_large_max_tokens_does_not_truncate() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", json={**BODY, "max_tokens": 1000})

    data = resp.json()
    assert data["choices"][0]["finish_reason"] == "stop"
    assert "Hello deterministic world" in data["choices"][0]["message"]["content"]


async def test_no_max_tokens_finishes_with_stop() -> None:
    async with _client() as client:
        resp = await client.post("/v1/chat/completions", json=BODY)

    assert resp.json()["choices"][0]["finish_reason"] == "stop"


def test_estimate_cost_known_models() -> None:
    assert estimate_cost_usd("gpt-4o-mini", 1000, 1000) == pytest.approx(0.00075)
    assert estimate_cost_usd("gpt-4o", 1000, 1000) == pytest.approx(0.0125)


def test_estimate_cost_unknown_model_uses_default_price() -> None:
    assert estimate_cost_usd("some-unknown-model", 1000, 1000) == pytest.approx(0.002)


def test_estimate_cost_is_deterministic_and_zero_for_no_tokens() -> None:
    assert estimate_cost_usd("gpt-4o-mini", 123, 456) == estimate_cost_usd("gpt-4o-mini", 123, 456)
    assert estimate_cost_usd("gpt-4o-mini", 0, 0) == 0.0
