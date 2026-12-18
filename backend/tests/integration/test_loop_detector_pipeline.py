"""Integration tests for SemanticLoopDetector inside the Gateway Proxy pipeline."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.cache.exact_cache import ExactCache  # noqa: E402
from app.cache.vector_index import SemanticVectorIndex  # noqa: E402
from app.config import Settings  # noqa: E402
from app.gateway import proxy as proxy_module  # noqa: E402
from app.gateway.providers import LLMProviderClient  # noqa: E402
from app.gateway.proxy import GatewayPipeline  # noqa: E402
from app.gateway.rate_limiter import TokenBucketRateLimiter  # noqa: E402
from app.main import create_app  # noqa: E402
from app.resilience.anomaly import CostAnomalyDetector  # noqa: E402
from app.resilience.circuit_breaker import CircuitBreaker  # noqa: E402
from app.resilience.loop_detector import SemanticLoopDetector  # noqa: E402
from app.security.auth import AuthService  # noqa: E402
from app.security.injection_guard import InjectionGuard  # noqa: E402
from app.security.pii_redactor import PIIRedactor  # noqa: E402
from mock_llm.server import app as mock_llm_app  # noqa: E402


async def test_gateway_halts_agent_loop_on_3rd_iteration_and_logs_429_telemetry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    telemetry_spy = AsyncMock()
    monkeypatch.setattr(proxy_module, "log_request_telemetry", telemetry_spy)

    test_app = create_app()
    mock_transport = httpx.ASGITransport(app=mock_llm_app)
    async with httpx.AsyncClient(transport=mock_transport, base_url="http://localhost:8001") as http_client:
        settings = Settings()
        cb = CircuitBreaker()
        test_app.state.gateway_pipeline = GatewayPipeline(
            auth_service=AuthService(settings=settings),
            pii_redactor=PIIRedactor(),
            injection_guard=InjectionGuard(),
            rate_limiter=TokenBucketRateLimiter(capacity=50, refill_per_sec=1.0),
            loop_detector=SemanticLoopDetector(window_size=5, similarity_threshold=0.88, max_repetitions=2),
            exact_cache=ExactCache(),
            vector_index=SemanticVectorIndex(similarity_threshold=0.99),
            anomaly_detector=CostAnomalyDetector(metrics_loader=lambda _pid: asyncio.sleep(0, result=None)),
            circuit_breaker=cb,
            provider_client=LLMProviderClient(
                settings=settings, http_client=http_client, circuit_breaker=cb
            ),
        )

        gateway_transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(transport=gateway_transport, base_url="http://test") as client:
            for iteration in range(2):
                ok = await client.post(
                    "/v1/chat/completions",
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {
                                "role": "user",
                                "content": "Retry tool call: database connection timed out",
                            }
                        ],
                        "session_id": "agent-loop-session",
                    },
                )
                assert ok.status_code == 200, f"iteration {iteration + 1} failed: {ok.text}"

            # 3rd iteration triggers Stage 3 SemanticLoopDetector before cache/upstream
            halted = await client.post(
                "/v1/chat/completions",
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "user",
                            "content": "Retry tool call: database connection timeout",
                        }
                    ],
                    "session_id": "agent-loop-session",
                },
            )

    assert halted.status_code == 429
    assert halted.json()["detail"]["blocked_reason"] == "semantic_loop_detected"
    assert telemetry_spy.await_count == 3
    assert telemetry_spy.await_args_list[2].args[2] == 429
