"""Integration tests verifying the TokenShield Walking Skeleton end-to-end."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

# Allow importing standalone mock_llm/server.py from monorepo root
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import main as main_module  # noqa: E402
from app.gateway import proxy as proxy_module  # noqa: E402
from app.main import create_app  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402


class _FakeDbManager:
    def __init__(self, healthy: bool = True, detail: str = "ok") -> None:
        self.healthy = healthy
        self.detail = detail

    async def check_health(self) -> tuple[bool, str]:
        return self.healthy, self.detail

    async def dispose(self) -> None:
        return None


class _FakeRedis:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy

    async def ping(self) -> bool:
        if not self.healthy:
            raise ConnectionError("Redis unreachable")
        return True

    async def aclose(self) -> None:
        return None


async def test_health_endpoint_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    test_app = create_app()
    fake_db = _FakeDbManager(healthy=True, detail="ok")
    monkeypatch.setattr(main_module, "get_db_manager", lambda: fake_db)
    test_app.state.redis_client = _FakeRedis(healthy=True)

    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["checks"]["postgres"]["healthy"] is True
    assert body["checks"]["redis"]["healthy"] is True


async def test_health_endpoint_degraded_when_redis_down(monkeypatch: pytest.MonkeyPatch) -> None:
    test_app = create_app()
    fake_db = _FakeDbManager(healthy=True, detail="ok")
    monkeypatch.setattr(main_module, "get_db_manager", lambda: fake_db)
    test_app.state.redis_client = _FakeRedis(healthy=False)

    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")

    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["checks"]["postgres"]["healthy"] is True
    assert body["checks"]["redis"]["healthy"] is False


async def test_chat_completions_passthrough_against_mock_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    mock_http_client = httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001")
    test_app.state.http_client = mock_http_client

    telemetry_spy = AsyncMock()
    monkeypatch.setattr(proxy_module, "log_request_telemetry", telemetry_spy)

    gateway_transport = httpx.ASGITransport(app=test_app)
    try:
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            resp = await client.post(
                "/v1/chat/completions",
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "Hello from walking skeleton"}],
                    "temperature": 0.0,
                    "session_id": "walk-session-1",
                },
            )
    finally:
        await mock_http_client.aclose()

    assert resp.status_code == 200
    data = resp.json()
    assert data["object"] == "chat.completion"
    assert data["model"] == "gpt-4o-mini"
    assert "[mock_llm:gpt-4o-mini:" in data["choices"][0]["message"]["content"]
    assert data["usage"]["total_tokens"] > 0

    meta = data["tokenshield_meta"]
    assert meta["cache_hit"] is False
    assert meta["cache_tier"] == "none"
    assert meta["provider_used"] == "primary_mock_llm"
    assert meta["blocked_reason"] is None
    assert meta["latency_ms"] >= 0.0
    assert meta["cost_usd"] > 0.0
    assert meta["saved_usd"] == 0.0
    telemetry_spy.assert_awaited_once()


@pytest.mark.parametrize("mock_mode,expected_status", [("429", 429), ("500", 500)])
async def test_mock_llm_failure_simulation_modes(
    monkeypatch: pytest.MonkeyPatch,
    mock_mode: str,
    expected_status: int,
) -> None:
    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    mock_http_client = httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001")
    test_app.state.http_client = mock_http_client

    monkeypatch.setattr(proxy_module, "log_request_telemetry", AsyncMock())

    gateway_transport = httpx.ASGITransport(app=test_app)
    try:
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            resp = await client.post(
                "/v1/chat/completions",
                headers={"X-Mock-Mode": mock_mode},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "Trigger failure mode"}],
                },
            )
    finally:
        await mock_http_client.aclose()

    assert resp.status_code == expected_status
