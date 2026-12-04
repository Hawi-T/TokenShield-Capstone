"""Frozen Pydantic v2 contracts for the TokenShield middleware pipeline.

Contract Ownership: Project Coordinator (shared across Sub-Groups 1-5).
All models use `frozen=True` so inter-module handoffs use explicit
`model_copy(update=...)` transitions with zero shared-state side effects.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    """OpenAI-compatible chat message."""

    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant", "tool"]
    content: str = Field(min_length=1)
    name: str | None = None


class ChatCompletionRequest(BaseModel):
    """OpenAI-compatible chat completion request extended with optional session_id."""

    model_config = ConfigDict(frozen=True)

    model: str = Field(default="gpt-4o-mini", min_length=1)
    messages: tuple[ChatMessage, ...] = Field(min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)
    session_id: str | None = Field(default=None, max_length=128)
    stream: bool = False
    user: str | None = None


class ChatChoice(BaseModel):
    """Single completion choice in an OpenAI-compatible response."""

    model_config = ConfigDict(frozen=True)

    index: int = 0
    message: ChatMessage
    finish_reason: str | None = "stop"


class UsageInfo(BaseModel):
    """Token accounting breakdown."""

    model_config = ConfigDict(frozen=True)

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class TokenShieldMeta(BaseModel):
    """Gateway telemetry metadata attached to every ChatCompletionResponse."""

    model_config = ConfigDict(frozen=True)

    cache_hit: bool = False
    cache_tier: Literal["none", "exact", "semantic"] = "none"
    similarity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    saved_usd: float = Field(default=0.0, ge=0.0)
    blocked_reason: str | None = None
    provider_used: str = "none"


class ChatCompletionResponse(BaseModel):
    """OpenAI-compatible chat completion response with TokenShield metadata."""

    model_config = ConfigDict(frozen=True)

    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: tuple[ChatChoice, ...]
    usage: UsageInfo
    tokenshield_meta: TokenShieldMeta


class GatewayContext(BaseModel):
    """Immutable internal pipeline state passed sequentially across Sub-Groups 1-5."""

    model_config = ConfigDict(frozen=True)

    request_id: str = Field(default_factory=lambda: f"req_{uuid.uuid4().hex}")
    request: ChatCompletionRequest
    started_at_perf: float = Field(default_factory=time.perf_counter)

    # Populated by Sub-Group 4 (Security)
    org_id: str | None = None
    project_id: str | None = None
    api_key_id: str | None = None
    sanitized_messages: tuple[ChatMessage, ...] = ()
    redacted_entities: tuple[str, ...] = ()
    prompt_text: str = ""

    # Populated by Sub-Group 1 (Rate Limiter)
    rate_limit_remaining: int | None = None

    # Populated by Sub-Group 3 (Resilience)
    session_id: str | None = None
    loop_detected: bool = False
    blocked_reason: str | None = None

    # Populated by Sub-Group 2 (Cache & Intent Verifier)
    embedding: tuple[float, ...] | None = None
    cache_hit: bool = False
    cache_tier: Literal["none", "exact", "semantic"] = "none"
    similarity_score: float | None = None
    cached_response: ChatCompletionResponse | None = None

    # Populated by Sub-Group 1 & 3 (Provider & Failover)
    provider_used: str = "none"
    extra_headers: dict[str, str] = Field(default_factory=dict)
    debug_notes: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_request(
        cls,
        request: ChatCompletionRequest,
        extra_headers: dict[str, str] | None = None,
    ) -> GatewayContext:
        """Construct an initial GatewayContext from an incoming ChatCompletionRequest."""
        combined_prompt = "\n".join(f"{m.role}: {m.content}" for m in request.messages)
        return cls(
            request=request,
            sanitized_messages=request.messages,
            prompt_text=combined_prompt,
            session_id=request.session_id,
            extra_headers=extra_headers or {},
        )
