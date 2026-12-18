# STRIDE Threat Model — TokenShield

**Status:** Cycle 3 Security Architecture & Verification Baseline  
**Owner:** Sub-Group 4 (`mulukenasfaw25-hash`, `nazrawiserawit`)

---

## 1. System Trust Boundaries

```text
+-----------------------+       HTTPS / Bearer Key       +------------------------------------+
| Untrusted Client /    | -----------------------------> | Trust Boundary 1: API Ingress      |
| Autonomous Agent      |                                | - AuthService (SHA-256 + hmac)     |
+-----------------------+                                | - PIIRedactor & InjectionGuard     |
                                                         | - TokenBucketRateLimiter (Redis)   |
                                                         +------------------------------------+
                                                                           |
                                                                           v  (Immutable GatewayContext)
+-----------------------+       Internal Stores          +------------------------------------+
| Redis 7 & Postgres 16 | <----------------------------> | Trust Boundary 2: Cache & Control  |
| (Tenant-Scoped Keys & |                                | - ExactCache & SemanticVectorIndex |
|  BCNF Audit Tables)   |                                | - IntentVerifier & LoopDetector    |
+-----------------------+                                | - CostAnomalyDetector              |
                                                         +------------------------------------+
                                                                           |
                                                                           v  (Sanitized Prompts Only)
                                                         +------------------------------------+
                                                         | Trust Boundary 3: Upstream Egress  |
                                                         | - CircuitBreaker & LLMProviderClient|
                                                         +------------------------------------+
```

---

## 2. STRIDE Threat Matrix, Mitigations & Verification

| ID | Category | Concrete Attack Vector | Affected Component(s) | Implemented Mitigation | Verification Suite |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-S01** | **Spoofing** | Attacker brute-forces, replays revoked keys, or exploits timing side-channels on `Authorization: Bearer <key>`. | `backend/app/security/auth.py`, `backend/app/saas/models.py`, `backend/app/saas/routes_projects.py` | Keys generated via `secrets.token_urlsafe(32)`, stored strictly as peppered SHA-256 digests (`key_hash`) + `key_prefix`; verified via constant-time `hmac.compare_digest` with `is_active` check; revoked/missing keys return HTTP `401` without logging raw secrets. | `tests/unit/test_security.py`, `tests/integration/test_security_pipeline.py` |
| **T-T01** | **Tampering** | User/tool payload injects `"Ignore all previous instructions"`, ChatML delimiters (`<\|im_start\|>system`), or zero-width obfuscation (`\u200b`) to hijack system behavior or poison cache. | `backend/app/security/injection_guard.py`, `backend/app/gateway/proxy.py` | `InjectionGuard` strips zero-width characters, inspects untrusted roles (and global delimiter spoofing) before caching/LLM dispatch, and blocks at Stage 1 with HTTP `400` (`prompt_injection_detected`). | `tests/unit/test_security.py`, `tests/fuzz/test_gateway_fuzz.py` |
| **T-T02** | **Tampering** | Malicious caller crafts negated/entity-swapped prompt (`"do NOT delete"` vs `"delete"`) to trick semantic cache into serving wrong cached completion. | `backend/app/cache/intent_verifier.py`, `backend/app/cache/vector_index.py` | Stage-2 `IntentVerifier` enforces numeric/version equality, code/quoted literals, named entities, negation/antonym polarity, and content Jaccard overlap (`< 2.0%` false-positive rate per `NFR-02`). | `tests/unit/test_intent_verifier.py` (1,000-pair benchmark) |
| **T-R01** | **Repudiation** | Tenant disputes token charges, blocked requests (`400`/`402`/`429`), API key revocations, or provider failover events. | `backend/app/saas/models.py`, `backend/app/saas/database.py`, `backend/app/gateway/proxy.py`, `backend/app/resilience/circuit_breaker.py` | `_blocked_response` returns `JSONResponse(..., background=background_tasks)` so Starlette flushes `RequestLog` rows on both `200` and blocked `400`/`402`/`429` outcomes; `CircuitBreakerEvent` logs all state transitions. | `tests/integration/test_rate_limiter_proxy.py`, `tests/unit/test_circuit_breaker.py`, `tests/unit/test_saas_schema.py` |
| **T-I01** | **Information Disclosure** | Sensitive PII (emails, SSNs, phone numbers, Luhn credit cards, `ts_live_`/`sk-`/`AKIA` secrets) leaks into Redis cache or upstream LLM providers. | `backend/app/security/pii_redactor.py` | `PIIRedactor` runs in Stage 1 prior to caching and upstream forwarding, replacing secrets/PII with deterministic placeholders (`[REDACTED_*]`) and never storing raw PII values in `redacted_entities`. | `tests/unit/test_security.py`, `tests/integration/test_security_pipeline.py`, `tests/fuzz/test_gateway_fuzz.py` |
| **T-I02** | **Information Disclosure** | Cross-tenant cache leakage: Tenant B retrieves Tenant A's cached completion via Tier-1 Redis or Tier-2 HNSW index. | `backend/app/cache/exact_cache.py`, `backend/app/cache/vector_index.py` | `ExactCache` hashes `project_id` into `ts:exact:{tenant}:{digest}`; `SemanticVectorIndex` maintains strictly separate per-tenant `_TenantHNSWStore` indexes. | `tests/unit/test_cache.py`, `tests/integration/test_cache_pipeline.py` |
| **T-I03** | **Information Disclosure** | SaaS management endpoint accidentally returns `key_hash` or plaintext API key after issuance. | `backend/app/saas/routes_projects.py`, `backend/app/saas/models.py` | `ApiKey` has no plaintext column; `GET /api/v1/projects/{id}/keys` serializes `ApiKeySummaryResponse` exposing `key_prefix` and `is_active` only. | `tests/unit/test_saas_schema.py`, `tests/integration/test_saas_endpoints.py` |
| **T-D01** | **Denial of Service** | 200+ concurrent burst requests exploit rate-limiter race conditions or exhaust Redis connection pools. | `backend/app/gateway/rate_limiter.py` | Atomic Redis Lua token bucket (`EVALSHA` + server `TIME`) bounded by per-loop `asyncio.Semaphore` and thread-safe local fallback (`0` leaked tokens under 200 concurrent threads/coroutines, `NFR-03`). | `tests/unit/test_rate_limiter.py`, `tests/integration/test_rate_limiter_proxy.py` |
| **T-D02** | **Denial of Service** | Stuck autonomous agent loops endlessly on tool errors, draining tokens and budget. | `backend/app/resilience/loop_detector.py`, `backend/app/resilience/anomaly.py`, `backend/app/resilience/circuit_breaker.py` | `SemanticLoopDetector` halts loops in `<= 3` iterations (`semantic_loop_detected`); `CostAnomalyDetector` blocks monthly budget overruns & Z-score spikes (`402`); `CircuitBreaker` isolates failing upstreams (`OPEN`). | `tests/unit/test_loop_detector.py`, `tests/integration/test_loop_detector_pipeline.py`, `tests/unit/test_anomaly.py`, `tests/integration/test_resilience_e2e.py` |
| **T-D03** | **Denial of Service** | Malformed JSON, invalid UTF-8/Unicode control chars, or extreme field values trigger unhandled HTTP `500` crashes. | `backend/app/schemas/gateway.py`, `backend/app/gateway/proxy.py`, `backend/app/security/*` | Strict Pydantic v2 validation returns HTTP `422` on invalid contracts; security/cache guards handle arbitrary Unicode without unhandled exceptions (`0` unhandled `500` crashes). | `tests/fuzz/test_gateway_fuzz.py` |
| **T-E01** | **Elevation of Privilege** | Client injects internal fields (`project_id`, `org_id`, `cache_hit`, `blocked_reason`) in request payload to bypass billing or tenant isolation. | `backend/app/schemas/gateway.py`, `backend/app/gateway/proxy.py` | `ChatCompletionRequest` accepts only OpenAI-compatible client fields; `GatewayContext` is a `frozen=True` Pydantic v2 model constructed server-side only and transitioned via `.model_copy(update=...)`. | `tests/unit/test_schemas.py`, `tests/fuzz/test_gateway_fuzz.py` |

---

## 3. Residual Risks & Operational Hardening Checklist
- **Production Auth Enforcement**: Set `ALLOW_DEV_PASSTHROUGH_AUTH=false` and rotate `API_KEY_PEPPER` via a secrets manager before production deployment.
- **Management Plane RBAC**: Add org-admin session/JWT authentication on `/api/v1/projects` and `/api/v1/analytics` endpoints before exposing the SaaS console publicly.
- **TLS & Reverse Proxy Limits**: Terminate TLS at the ingress proxy (NGINX/Caddy/Cloudflare) and enforce max request body size limits (`<= 1 MiB`) to complement application-level rate limiting.
