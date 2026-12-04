"""Upstream LLM Provider Client & Failover Routing (Sub-Group 1)."""

from __future__ import annotations

import time
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.config import Settings, get_settings
from app.resilience.circuit_breaker import CircuitBreaker
from app.schemas.gateway import (
    ChatChoice,
    ChatCompletionResponse,
    ChatMessage,
    GatewayContext,
    TokenShieldMeta,
    UsageInfo,
)

# Simple deterministic pricing table ($ per 1K tokens) for baseline cost accounting
_MODEL_PRICE_PER_1K_USD: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
}
_DEFAULT_PRICE_PER_1K_USD = (0.00050, 0.00150)


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate completion cost in USD from model token pricing."""
    in_price, out_price = _MODEL_PRICE_PER_1K_USD.get(model, _DEFAULT_PRICE_PER_1K_USD)
    return round((prompt_tokens / 1000.0) * in_price + (completion_tokens / 1000.0) * out_price, 8)


class LLMProviderClient:
    """Forwards cache-miss requests to configured OpenAI-compatible upstream providers (FR-GW-03)."""

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._http_client = http_client
        self.circuit_breaker = circuit_breaker or CircuitBreaker(
            failure_threshold=self.settings.circuit_breaker_failure_threshold,
            recovery_seconds=self.settings.circuit_breaker_recovery_seconds,
        )

    def _provider_candidates(self) -> list[tuple[str, str]]:
        candidates = [("primary_mock_llm", self.settings.primary_provider_url)]
        if self.settings.fallback_provider_url != self.settings.primary_provider_url:
            candidates.append(("fallback_provider", self.settings.fallback_provider_url))
        return candidates

    async def complete(self, ctx: GatewayContext) -> ChatCompletionResponse:
        """Dispatch request to the first healthy upstream provider and wrap with TokenShieldMeta."""
        payload: dict[str, Any] = {
            "model": ctx.request.model,
            "messages": [
                {"role": m.role, "content": m.content, **({"name": m.name} if m.name else {})}
                for m in (ctx.sanitized_messages or ctx.request.messages)
            ],
            "temperature": ctx.request.temperature,
            "stream": False,
        }
        if ctx.request.max_tokens is not None:
            payload["max_tokens"] = ctx.request.max_tokens

        forward_headers = {
            k: v for k, v in ctx.extra_headers.items() if k.lower() in {"x-mock-mode", "x-mock-latency-ms"}
        }

        last_error: Exception | None = None
        for provider_name, base_url in self._provider_candidates():
            if not await self.circuit_breaker.allow_request(provider_name):
                continue

            url = f"{base_url.rstrip('/')}/v1/chat/completions"
            try:
                raw_data = await self._post_completion(url, payload, forward_headers)
                await self.circuit_breaker.record_success(provider_name)
                return self._build_response(ctx, raw_data, provider_name)
            except httpx.HTTPStatusError as exc:
                await self.circuit_breaker.record_failure(provider_name, exc.response.status_code)
                last_error = exc
            except httpx.HTTPError as exc:
                await self.circuit_breaker.record_failure(provider_name, status.HTTP_502_BAD_GATEWAY)
                last_error = exc

        if isinstance(last_error, httpx.HTTPStatusError):
            raise HTTPException(
                status_code=last_error.response.status_code,
                detail=f"Upstream provider error: {last_error.response.text}",
            ) from last_error

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="All upstream LLM providers are unavailable or circuit-broken.",
        )

    async def _post_completion(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> dict[str, Any]:
        if self._http_client is not None:
            resp = await self._http_client.post(
                url,
                json=payload,
                headers=headers,
                timeout=self.settings.provider_timeout_seconds,
            )
            resp.raise_for_status()
            return resp.json()

        async with httpx.AsyncClient(timeout=self.settings.provider_timeout_seconds) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _build_response(
        ctx: GatewayContext,
        raw: dict[str, Any],
        provider_name: str,
    ) -> ChatCompletionResponse:
        elapsed_ms = round((time.perf_counter() - ctx.started_at_perf) * 1000.0, 3)
        usage_raw = raw.get("usage", {})
        usage = UsageInfo(
            prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
            completion_tokens=int(usage_raw.get("completion_tokens", 0)),
            total_tokens=int(usage_raw.get("total_tokens", 0)),
        )
        choices = tuple(
            ChatChoice(
                index=int(c.get("index", idx)),
                message=ChatMessage(
                    role=c["message"]["role"],
                    content=c["message"]["content"],
                    name=c["message"].get("name"),
                ),
                finish_reason=c.get("finish_reason", "stop"),
            )
            for idx, c in enumerate(raw.get("choices", []))
        )
        model_name = str(raw.get("model", ctx.request.model))
        cost_usd = estimate_cost_usd(model_name, usage.prompt_tokens, usage.completion_tokens)

        return ChatCompletionResponse(
            id=str(raw.get("id", f"chatcmpl-{ctx.request_id}")),
            created=int(raw.get("created", int(time.time()))),
            model=model_name,
            choices=choices,
            usage=usage,
            tokenshield_meta=TokenShieldMeta(
                cache_hit=False,
                cache_tier="none",
                similarity_score=None,
                latency_ms=elapsed_ms,
                cost_usd=cost_usd,
                saved_usd=0.0,
                blocked_reason=ctx.blocked_reason,
                provider_used=provider_name,
            ),
        )
