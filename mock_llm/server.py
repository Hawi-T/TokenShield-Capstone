"""Deterministic Mock LLM Server for TokenShield development and testing."""

from __future__ import annotations

import asyncio
import hashlib
import time
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

MAX_LATENCY_MS = 30000

app = FastAPI(
    title="TokenShield Mock LLM Server",
    version="0.1.0",
    description=(
        "Deterministic OpenAI-compatible mock server supporting normal, 429, and 500 simulation modes."
    ),
)


class MockChatMessage(BaseModel):
    role: str
    content: str
    name: str | None = None


class MockChatCompletionRequest(BaseModel):
    model: str = "gpt-4o-mini"
    messages: list[MockChatMessage] = Field(min_length=1)
    temperature: float = 0.0
    max_tokens: int | None = None
    stream: bool = False
    user: str | None = None


MockMode = Literal["normal", "rate_limit", "429", "outage", "500"]


def _resolve_mode(query_mode: str | None, header_mode: str | None) -> str:
    mode = (header_mode or query_mode or "normal").strip().lower()
    return mode


def _resolve_latency_ms(query_latency: int | None, header_latency: str | None) -> int:
    if header_latency is not None:
        try:
            return min(max(0, int(header_latency)), MAX_LATENCY_MS)
        except ValueError:
            return 0
    if query_latency is not None:
        return min(max(0, query_latency), MAX_LATENCY_MS)
    return 0


def _deterministic_token_count(text: str) -> int:
    """Compute a deterministic pseudo-token count from text length/words."""
    stripped = text.strip()
    if not stripped:
        return 1
    words = len(stripped.split())
    return max(1, words + len(stripped) // 16)


@app.get("/health")
async def health() -> dict[str, str]:
    """Healthcheck endpoint for Docker Compose and local diagnostics."""
    return {"status": "ok", "service": "mock_llm"}


@app.post("/v1/chat/completions")
async def chat_completions(
    payload: MockChatCompletionRequest,
    mode: str | None = Query(
        default=None,
        description="Simulation mode: normal, rate_limit (429), outage (500)",
    ),
    latency_ms: int | None = Query(
        default=None, ge=0, le=MAX_LATENCY_MS, description="Simulated processing delay in ms"
    ),
    x_mock_mode: str | None = Header(default=None, alias="X-Mock-Mode"),
    x_mock_latency_ms: str | None = Header(default=None, alias="X-Mock-Latency-Ms"),
) -> dict[str, Any]:
    """OpenAI-compatible deterministic completion endpoint with failure injection."""
    resolved_mode = _resolve_mode(mode, x_mock_mode)
    delay_ms = _resolve_latency_ms(latency_ms, x_mock_latency_ms)

    if delay_ms > 0:
        await asyncio.sleep(delay_ms / 1000.0)

    if resolved_mode in {"rate_limit", "429"}:
        raise HTTPException(
            status_code=429,
            detail={
                "error": {
                    "message": "Simulated upstream rate limit exceeded (HTTP 429).",
                    "type": "rate_limit_exceeded",
                    "code": "rate_limit_exceeded",
                }
            },
            headers={"Retry-After": "5"},
        )

    if resolved_mode in {"outage", "500"}:
        raise HTTPException(
            status_code=500,
            detail={
                "error": {
                    "message": "Simulated upstream provider outage (HTTP 500).",
                    "type": "server_error",
                    "code": "internal_server_error",
                }
            },
        )

    combined_prompt = "\n".join(f"{m.role}: {m.content}" for m in payload.messages)
    prompt_digest = hashlib.sha256(f"{payload.model}|{combined_prompt}".encode()).hexdigest()[:12]

    last_user_msg = next(
        (m.content for m in reversed(payload.messages) if m.role == "user"),
        payload.messages[-1].content,
    )
    completion_text = f"[mock_llm:{payload.model}:{prompt_digest}] Deterministic response to: {last_user_msg}"

    finish_reason = "stop"
    max_tokens = payload.max_tokens
    if max_tokens is not None and max_tokens > 0:
        words = completion_text.split()
        if len(words) > max_tokens:
            completion_text = " ".join(words[:max_tokens])
            finish_reason = "length"

    prompt_tokens = sum(_deterministic_token_count(m.content) for m in payload.messages)
    completion_tokens = _deterministic_token_count(completion_text)
    if max_tokens is not None and max_tokens > 0:
        completion_tokens = min(completion_tokens, max_tokens)
    total_tokens = prompt_tokens + completion_tokens

    return {
        "id": f"chatcmpl-mock-{prompt_digest}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": payload.model,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": completion_text,
                },
                "finish_reason": finish_reason,
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=8001, reload=False)
