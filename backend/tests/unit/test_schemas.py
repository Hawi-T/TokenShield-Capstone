"""Unit tests for frozen Pydantic v2 contracts and security/SaaS helpers."""

from __future__ import annotations

import pytest
from app.saas.routes_projects import hash_api_key
from app.schemas.gateway import (
    ChatChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    GatewayContext,
    TokenShieldMeta,
    UsageInfo,
)
from pydantic import ValidationError


def test_chat_completion_request_is_frozen() -> None:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=[ChatMessage(role="user", content="Hello TokenShield")],
        temperature=0.2,
        max_tokens=128,
        session_id="sess-001",
    )
    assert req.model == "gpt-4o-mini"
    assert req.session_id == "sess-001"
    assert len(req.messages) == 1

    with pytest.raises(ValidationError):
        req.model = "gpt-4o"  # type: ignore[misc]


def test_chat_completion_request_rejects_empty_messages_and_bad_temperature() -> None:
    with pytest.raises(ValidationError):
        ChatCompletionRequest(model="gpt-4o-mini", messages=[])

    with pytest.raises(ValidationError):
        ChatCompletionRequest(
            model="gpt-4o-mini",
            messages=[ChatMessage(role="user", content="Hi")],
            temperature=2.5,
        )


def test_gateway_context_immutable_transitions() -> None:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=[ChatMessage(role="user", content="What is rate limiting?")],
        session_id="agent-loop-1",
    )
    ctx = GatewayContext.from_request(req)
    assert ctx.project_id is None
    assert ctx.session_id == "agent-loop-1"
    assert "user: What is rate limiting?" in ctx.prompt_text

    updated = ctx.model_copy(update={"project_id": "proj-123", "rate_limit_remaining": 59})
    assert ctx.project_id is None
    assert updated.project_id == "proj-123"
    assert updated.rate_limit_remaining == 59


def test_chat_completion_response_contract() -> None:
    resp = ChatCompletionResponse(
        id="chatcmpl-123",
        created=1700000000,
        model="gpt-4o-mini",
        choices=(
            ChatChoice(
                index=0,
                message=ChatMessage(role="assistant", content="Token bucket limits bursts."),
            ),
        ),
        usage=UsageInfo(prompt_tokens=5, completion_tokens=4, total_tokens=9),
        tokenshield_meta=TokenShieldMeta(
            cache_hit=False,
            cache_tier="none",
            similarity_score=None,
            latency_ms=12.5,
            cost_usd=0.00001,
            saved_usd=0.0,
            blocked_reason=None,
            provider_used="primary_mock_llm",
        ),
    )
    assert resp.tokenshield_meta.provider_used == "primary_mock_llm"
    with pytest.raises(ValidationError):
        resp.tokenshield_meta = TokenShieldMeta()  # type: ignore[misc]


def test_api_key_hashing_never_matches_plaintext() -> None:
    raw = "ts_live_example_secret_token"
    digest = hash_api_key(raw, "test-pepper")
    assert digest != raw
    assert len(digest) == 64
    assert digest == hash_api_key(raw, "test-pepper")
    assert digest != hash_api_key(raw, "other-pepper")
