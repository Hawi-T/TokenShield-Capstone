"""Integration tests for LLMProviderClient multi-provider failover and accounting."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import HTTPException

# Allow importing standalone mock_llm/server.py from monorepo root
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.config import Settings  # noqa: E402
from app.gateway.providers import LLMProviderClient, estimate_cost_usd  # noqa: E402
from app.resilience.circuit_breaker import CircuitBreaker, CircuitState  # noqa: E402
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402

PRIMARY_URL = "http://primary.mock.local"
FALLBACK_URL = "http://fallback.mock.local"


def _make_settings(
    primary_url: str = PRIMARY_URL,
    fallback_url: str = FALLBACK_URL,
) -> Settings:
    return Settings(
        primary_provider_url=primary_url,
        fallback_provider_url=fallback_url,
    )


def _make_context(
    model: str = "gpt-4o-mini",
    content: str = "Hello failover",
    max_tokens: int | None = None,
) -> GatewayContext:
    req = ChatCompletionRequest(
        model=model,
        messages=(ChatMessage(role="user", content=content),),
        temperature=0.0,
        max_tokens=max_tokens,
    )
    return GatewayContext.from_request(req)


def _mock_completion_payload(
    model: str = "gpt-4o-mini",
    content: str = "Mock response",
    prompt_tokens: int = 12,
    completion_tokens: int = 8,
) -> dict[str, Any]:
    return {
        "id": "chatcmpl-mock-test",
        "object": "chat.completion",
        "created": 1700000000,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


async def test_healthy_primary_does_not_call_fallback() -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        if str(request.url).startswith(PRIMARY_URL):
            return httpx.Response(200, json=_mock_completion_payload(content="Primary reply"))
        return httpx.Response(200, json=_mock_completion_payload(content="Fallback reply"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        resp = await client.complete(_make_context())

    assert called_urls == [f"{PRIMARY_URL}/v1/chat/completions"]
    assert resp.choices[0].message.content == "Primary reply"
    assert resp.tokenshield_meta.provider_used == "primary_mock_llm"
    assert resp.tokenshield_meta.cost_usd == estimate_cost_usd("gpt-4o-mini", 12, 8)
    assert resp.tokenshield_meta.latency_ms >= 0.0


@pytest.mark.parametrize("failure_status", [500, 429])
async def test_primary_http_error_fails_over_to_fallback(failure_status: int) -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        if str(request.url).startswith(PRIMARY_URL):
            return httpx.Response(failure_status, json={"error": f"simulated {failure_status}"})
        return httpx.Response(200, json=_mock_completion_payload(content="Fallback reply"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        resp = await client.complete(_make_context())

    assert called_urls == [
        f"{PRIMARY_URL}/v1/chat/completions",
        f"{FALLBACK_URL}/v1/chat/completions",
    ]
    assert resp.choices[0].message.content == "Fallback reply"
    assert resp.tokenshield_meta.provider_used == "fallback_provider"
    assert resp.tokenshield_meta.cost_usd == estimate_cost_usd("gpt-4o-mini", 12, 8)
    assert resp.tokenshield_meta.latency_ms >= 0.0


@pytest.mark.parametrize(
    "exc_factory",
    [
        lambda req: httpx.ConnectError("Connection refused", request=req),
        lambda req: httpx.ReadTimeout("Upstream timed out", request=req),
    ],
    ids=["connect_error", "read_timeout"],
)
async def test_primary_transport_error_fails_over_to_fallback(
    exc_factory: Callable[[httpx.Request], httpx.HTTPError],
) -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        if str(request.url).startswith(PRIMARY_URL):
            raise exc_factory(request)
        return httpx.Response(200, json=_mock_completion_payload(content="Fallback after network error"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        resp = await client.complete(_make_context())

    assert called_urls == [
        f"{PRIMARY_URL}/v1/chat/completions",
        f"{FALLBACK_URL}/v1/chat/completions",
    ]
    assert resp.choices[0].message.content == "Fallback after network error"
    assert resp.tokenshield_meta.provider_used == "fallback_provider"
    assert resp.tokenshield_meta.cost_usd == estimate_cost_usd("gpt-4o-mini", 12, 8)
    assert resp.tokenshield_meta.latency_ms >= 0.0


@pytest.mark.parametrize(
    "primary_status,fallback_status",
    [(500, 500), (500, 429), (429, 500)],
)
async def test_both_providers_http_error_raises_upstream_status(
    primary_status: int,
    fallback_status: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        status_code = primary_status if str(request.url).startswith(PRIMARY_URL) else fallback_status
        return httpx.Response(status_code, text=f"error {status_code}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        with pytest.raises(HTTPException) as exc_info:
            await client.complete(_make_context())

    assert exc_info.value.status_code == fallback_status


async def test_both_providers_transport_error_raises_503() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("All upstreams unreachable", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        with pytest.raises(HTTPException) as exc_info:
            await client.complete(_make_context())

    assert exc_info.value.status_code == 503


async def test_all_providers_circuit_broken_raises_503() -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        return httpx.Response(200, json=_mock_completion_payload())

    cb = CircuitBreaker()
    cb._states["primary_mock_llm"] = CircuitState.OPEN
    cb._states["fallback_provider"] = CircuitState.OPEN

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(
            settings=_make_settings(),
            http_client=http_client,
            circuit_breaker=cb,
        )
        with pytest.raises(HTTPException) as exc_info:
            await client.complete(_make_context())

    assert exc_info.value.status_code == 503
    assert called_urls == []


async def test_open_circuit_breaker_skips_primary_and_uses_fallback() -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        return httpx.Response(200, json=_mock_completion_payload(content="Fallback via CB"))

    cb = CircuitBreaker()
    cb._states["primary_mock_llm"] = CircuitState.OPEN

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(
            settings=_make_settings(),
            http_client=http_client,
            circuit_breaker=cb,
        )
        resp = await client.complete(_make_context())

    assert called_urls == [f"{FALLBACK_URL}/v1/chat/completions"]
    assert resp.choices[0].message.content == "Fallback via CB"
    assert resp.tokenshield_meta.provider_used == "fallback_provider"


async def test_same_primary_and_fallback_url_adds_no_fallback_candidate() -> None:
    called_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append(str(request.url))
        return httpx.Response(500, text="primary outage")

    settings = _make_settings(primary_url=PRIMARY_URL, fallback_url=PRIMARY_URL)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=settings, http_client=http_client)
        assert client._provider_candidates() == [("primary_mock_llm", PRIMARY_URL)]

        with pytest.raises(HTTPException) as exc_info:
            await client.complete(_make_context())

    assert exc_info.value.status_code == 500
    assert called_urls == [f"{PRIMARY_URL}/v1/chat/completions"]


async def test_max_tokens_forwarded_only_when_set() -> None:
    captured_payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(request.content.decode()))
        return httpx.Response(200, json=_mock_completion_payload())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        await client.complete(_make_context(max_tokens=42))
        await client.complete(_make_context(max_tokens=None))

    assert captured_payloads[0]["max_tokens"] == 42
    assert "max_tokens" not in captured_payloads[1]


async def test_cost_usd_is_deterministic_and_matches_estimate() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_mock_completion_payload(model="gpt-4o", prompt_tokens=150, completion_tokens=75),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = LLMProviderClient(settings=_make_settings(), http_client=http_client)
        first = await client.complete(_make_context(model="gpt-4o"))
        second = await client.complete(_make_context(model="gpt-4o"))

    expected_cost = estimate_cost_usd("gpt-4o", 150, 75)
    assert first.tokenshield_meta.cost_usd == expected_cost
    assert second.tokenshield_meta.cost_usd == expected_cost
    assert first.tokenshield_meta.latency_ms >= 0.0
    assert second.tokenshield_meta.latency_ms >= 0.0


async def test_end_to_end_healthy_primary_against_real_mock_llm_app() -> None:
    transport = httpx.ASGITransport(app=mock_llm_app)
    settings = _make_settings(
        primary_url="http://localhost:8001",
        fallback_url="http://localhost:8002",
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://localhost:8001") as http_client:
        client = LLMProviderClient(settings=settings, http_client=http_client)
        resp = await client.complete(_make_context(max_tokens=5))

    assert resp.tokenshield_meta.provider_used == "primary_mock_llm"
    assert resp.choices[0].finish_reason == "length"
    assert resp.usage.completion_tokens <= 5
    assert resp.tokenshield_meta.cost_usd == estimate_cost_usd(
        "gpt-4o-mini",
        resp.usage.prompt_tokens,
        resp.usage.completion_tokens,
    )
    assert resp.tokenshield_meta.latency_ms >= 0.0
