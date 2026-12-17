"""Gateway Reverse Proxy executing the frozen 7-stage middleware pipeline (Sub-Group 1)."""

from __future__ import annotations

import time
from dataclasses import dataclass

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, status
from fastapi.responses import JSONResponse

from app.cache.exact_cache import ExactCache
from app.cache.vector_index import SemanticVectorIndex
from app.config import Settings, get_settings
from app.gateway.providers import LLMProviderClient
from app.gateway.rate_limiter import TokenBucketRateLimiter
from app.resilience.anomaly import CostAnomalyDetector
from app.resilience.circuit_breaker import CircuitBreaker
from app.resilience.loop_detector import SemanticLoopDetector
from app.saas.database import log_request_telemetry
from app.schemas.gateway import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    GatewayContext,
    TokenShieldMeta,
    UsageInfo,
)
from app.security.auth import AuthService
from app.security.injection_guard import InjectionGuard
from app.security.pii_redactor import PIIRedactor

router = APIRouter(tags=["Gateway Proxy"])


@dataclass(frozen=True)
class GatewayPipeline:
    """Container bundling the isolated Sub-Group 1-4 service dependencies."""

    auth_service: AuthService
    pii_redactor: PIIRedactor
    injection_guard: InjectionGuard
    rate_limiter: TokenBucketRateLimiter
    loop_detector: SemanticLoopDetector
    exact_cache: ExactCache
    vector_index: SemanticVectorIndex
    anomaly_detector: CostAnomalyDetector
    circuit_breaker: CircuitBreaker
    provider_client: LLMProviderClient


def get_gateway_pipeline(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> GatewayPipeline:
    """Build or retrieve the gateway pipeline from app.state for clean testability."""
    existing = getattr(request.app.state, "gateway_pipeline", None)
    if existing is not None:
        return existing

    http_client = getattr(request.app.state, "http_client", None)
    redis_client = getattr(request.app.state, "redis_client", None)
    circuit_breaker = CircuitBreaker(
        failure_threshold=settings.circuit_breaker_failure_threshold,
        recovery_seconds=settings.circuit_breaker_recovery_seconds,
    )
    return GatewayPipeline(
        auth_service=AuthService(settings=settings),
        pii_redactor=PIIRedactor(),
        injection_guard=InjectionGuard(),
        rate_limiter=TokenBucketRateLimiter(
            capacity=settings.default_rate_limit_capacity,
            refill_per_sec=settings.default_rate_limit_refill_per_sec,
            redis_client=redis_client,
        ),
        loop_detector=SemanticLoopDetector(window_size=settings.loop_detection_window),
        exact_cache=ExactCache(ttl_seconds=settings.exact_cache_ttl_seconds),
        vector_index=SemanticVectorIndex(similarity_threshold=settings.semantic_similarity_threshold),
        anomaly_detector=CostAnomalyDetector(),
        circuit_breaker=circuit_breaker,
        provider_client=LLMProviderClient(
            settings=settings,
            http_client=http_client,
            circuit_breaker=circuit_breaker,
        ),
    )


def _finalize_cached_response(ctx: GatewayContext) -> ChatCompletionResponse:
    assert ctx.cached_response is not None
    elapsed_ms = round((time.perf_counter() - ctx.started_at_perf) * 1000.0, 3)
    prev_meta = ctx.cached_response.tokenshield_meta
    updated_meta = prev_meta.model_copy(
        update={
            "cache_hit": True,
            "cache_tier": ctx.cache_tier,
            "similarity_score": ctx.similarity_score,
            "latency_ms": elapsed_ms,
            "cost_usd": 0.0,
            "saved_usd": prev_meta.cost_usd or prev_meta.saved_usd,
            "provider_used": "cache",
        }
    )
    return ctx.cached_response.model_copy(update={"tokenshield_meta": updated_meta})


def _build_blocked_telemetry_response(ctx: GatewayContext, reason: str) -> ChatCompletionResponse:
    """Create a zero-cost telemetry response payload when a request is blocked pre-upstream."""
    elapsed_ms = round((time.perf_counter() - ctx.started_at_perf) * 1000.0, 3)
    return ChatCompletionResponse(
        id=f"chatcmpl-blocked-{ctx.request_id}",
        created=int(time.time()),
        model=ctx.request.model,
        choices=(),
        usage=UsageInfo(prompt_tokens=0, completion_tokens=0, total_tokens=0),
        tokenshield_meta=TokenShieldMeta(
            cache_hit=False,
            cache_tier="none",
            similarity_score=None,
            latency_ms=elapsed_ms,
            cost_usd=0.0,
            saved_usd=0.0,
            blocked_reason=reason,
            provider_used="none",
        ),
    )


def _blocked_response(
    ctx: GatewayContext,
    background_tasks: BackgroundTasks,
    status_code: int,
    reason: str,
    *,
    detail: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Record telemetry for a blocked request and return an HTTP error JSONResponse."""
    telemetry = _build_blocked_telemetry_response(ctx, reason)
    background_tasks.add_task(log_request_telemetry, ctx, telemetry, status_code)
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail or {"blocked_reason": reason}},
        headers=headers,
        background=background_tasks,
    )


@router.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    payload: ChatCompletionRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    authorization: str | None = Header(default=None),
    pipeline: GatewayPipeline = Depends(get_gateway_pipeline),
) -> ChatCompletionResponse | JSONResponse:
    """OpenAI-compatible chat completion endpoint enforcing the frozen middleware pipeline:

    1. Auth & Security Guardrails
    2. Atomic Token-Bucket Rate Limiter
    3. Semantic Loop Detector
    4. Tier-1 Exact Cache
    5. Tier-2 HNSW Semantic Cache & Intent Verifier
    6. Circuit Breaker & Provider Failover
    7. Async PostgreSQL Telemetry Log
    """
    extra_headers = {k: v for k, v in request.headers.items()}
    ctx = GatewayContext.from_request(payload, extra_headers=extra_headers)

    # Stage 1: Auth & Security Guardrails (Sub-Group 4)
    ctx = await pipeline.auth_service.authenticate(authorization, ctx)
    ctx = await pipeline.pii_redactor.redact(ctx)
    ctx = await pipeline.injection_guard.inspect(ctx)
    if ctx.blocked_reason is not None:
        return _blocked_response(
            ctx,
            background_tasks,
            status.HTTP_400_BAD_REQUEST,
            ctx.blocked_reason,
        )

    # Stage 2: Atomic Token-Bucket Rate Limiter (Sub-Group 1)
    ctx = await pipeline.rate_limiter.consume(ctx)
    if ctx.blocked_reason is not None:
        retry_after = int(ctx.debug_notes.get("retry_after_seconds", 1))
        return _blocked_response(
            ctx,
            background_tasks,
            status.HTTP_429_TOO_MANY_REQUESTS,
            ctx.blocked_reason,
            detail={"blocked_reason": ctx.blocked_reason, "retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )

    # Stage 3: Semantic Loop Detector (Sub-Group 3)
    ctx = await pipeline.loop_detector.check(ctx)
    if ctx.loop_detected or ctx.blocked_reason is not None:
        reason = ctx.blocked_reason or "semantic_loop_detected"
        return _blocked_response(
            ctx,
            background_tasks,
            status.HTTP_429_TOO_MANY_REQUESTS,
            reason,
        )

    # Stage 4: Tier-1 Exact Cache (Sub-Group 2)
    ctx = await pipeline.exact_cache.lookup(ctx)
    if ctx.cache_hit and ctx.cached_response is not None:
        response = _finalize_cached_response(ctx)
        background_tasks.add_task(log_request_telemetry, ctx, response, status.HTTP_200_OK)
        return response

    # Stage 5: Tier-2 HNSW Semantic Cache & Intent Verifier (Sub-Group 2)
    ctx = await pipeline.vector_index.lookup(ctx)
    if ctx.cache_hit and ctx.cached_response is not None:
        response = _finalize_cached_response(ctx)
        background_tasks.add_task(log_request_telemetry, ctx, response, status.HTTP_200_OK)
        return response

    # Stage 6: Circuit Breaker, Cost Anomaly Guard & Provider Failover (Sub-Group 3 & 1)
    ctx = await pipeline.anomaly_detector.check_budget(ctx)
    if ctx.blocked_reason is not None:
        return _blocked_response(
            ctx,
            background_tasks,
            status.HTTP_402_PAYMENT_REQUIRED,
            ctx.blocked_reason,
        )

    response = await pipeline.provider_client.complete(ctx)

    # Populate Tier-1 & Tier-2 caches asynchronously or inline
    await pipeline.exact_cache.store(ctx, response)
    await pipeline.vector_index.store(ctx, response)

    # Stage 7: Async PostgreSQL Telemetry Log (Sub-Group 5)
    background_tasks.add_task(log_request_telemetry, ctx, response, status.HTTP_200_OK)
    return response
