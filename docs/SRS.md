# Software Requirements Specification (SRS) — TokenShield

**Document Type:** Lean Contract-First SRS  
**System:** TokenShield — High-Concurrency LLM API Gateway with Intent-Verified Semantic Caching, Loop Detection, and Cost-Anomaly Circuit Breaking

---

## 1. Functional Requirements (FR)

### Sub-Group 1: Gateway & Atomic Rate Limiting (`backend/app/gateway/`)

| ID | Requirement | Target Module | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-GW-01** | **OpenAI-Compatible Chat Proxy**: Expose `POST /v1/chat/completions` accepting `ChatCompletionRequest` and returning `ChatCompletionResponse` enriched with `tokenshield_meta`. | `gateway/proxy.py` | Valid requests execute the frozen 7-stage pipeline and return HTTP 200 with OpenAI-compatible payload and telemetry metadata. |
| **FR-GW-02** | **Atomic Token-Bucket Rate Limiter**: Enforce per-project/API-key request and token rate limits using an atomic Redis Lua script. | `gateway/rate_limiter.py` | Under concurrent bursts, zero race-condition token leaks occur (`NFR-03`); exceeded limits return HTTP 429 with `Retry-After`. |
| **FR-GW-03** | **Multi-Provider Upstream Routing & Failover**: Forward cache-miss requests via async `httpx` to configured primary and fallback OpenAI-compatible providers. | `gateway/providers.py` | Primary failures trigger automatic fallback routing when an alternate healthy provider is configured. |

### Sub-Group 2: Two-Tier Semantic Cache & Intent Verification (`backend/app/cache/`)

| ID | Requirement | Target Module | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-CACHE-01** | **Tier-1 Exact Cache**: Compute deterministic tenant-scoped SHA-256 key over normalized model, temperature, and sanitized messages stored in Redis with TTL. | `cache/exact_cache.py` | Identical repeat requests return `cache_hit=True, cache_tier="exact"` without invoking upstream LLM providers. |
| **FR-CACHE-02** | **Tier-2 HNSW Semantic Vector Index**: Embed prompts with `sentence-transformers` and index/query per-tenant vectors using `hnswlib`. | `cache/vector_index.py` | Semantically similar prompts above threshold retrieve candidate responses within p95 < 50ms (`NFR-01`). |
| **FR-CACHE-03** | **Intent Verification Gate**: Validate semantic cache candidates for logical/intent equivalence (handling negations, entity swaps, and numeric diffs) before returning a cache hit. | `cache/intent_verifier.py` | Opposite-intent or entity-mismatched prompts are rejected as cache misses, keeping false-positive rate < 2% (`NFR-02`). |
| **FR-CACHE-04** | **Tenant-Isolated Cache Population & Invalidation**: Store verified responses in Tier-1 and Tier-2 indexes isolated by `project_id` and record cache metadata. | `cache/exact_cache.py`, `cache/vector_index.py` | Tenant A never receives cached responses belonging to Tenant B. |

### Sub-Group 3: Resilience, Loop Detection & Cost-Anomaly Circuit Breaking (`backend/app/resilience/`)

| ID | Requirement | Target Module | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-RES-01** | **Agentic Semantic Loop Detection**: Track rolling window of recent prompts per `session_id` and block infinite/repetitive agent loops. | `resilience/loop_detector.py` | Repeated semantically equivalent prompts within the sliding window are intercepted with `blocked_reason="semantic_loop_detected"`. |
| **FR-RES-02** | **3-State Provider Circuit Breaker**: Implement `CLOSED -> OPEN -> HALF_OPEN` circuit breaker per upstream provider reacting to `429`/`5xx`/timeouts, logging transitions to `circuit_breaker_events`. | `resilience/circuit_breaker.py` | Consecutive failures trip circuit to `OPEN`, trigger immediate failover, and probe recovery after cooldown. |
| **FR-RES-03** | **Cost-Anomaly & Budget Circuit Breaking**: Detect abnormal spend spikes or monthly project budget exhaustion and halt upstream calls before runaway cost. | `resilience/anomaly.py` | Requests exceeding project budget or anomaly thresholds are blocked cleanly before upstream dispatch. |

### Sub-Group 4: Auth, Security Guardrails & Privacy (`backend/app/security/`)

| ID | Requirement | Target Module | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-SEC-01** | **Salted SHA-256 API Key Authentication**: Authenticate `Authorization: Bearer <key>` headers using peppered/salted SHA-256 lookup against `api_keys`; never store or log plaintext keys. | `security/auth.py` | Invalid/revoked keys receive HTTP 401; valid keys populate `org_id`, `project_id`, and `api_key_id` in `GatewayContext`. |
| **FR-SEC-02** | **PII Redaction Pre-Processor**: Detect and mask sensitive entities (emails, phone numbers, SSNs, API secrets, credit cards) before caching or upstream transmission. | `security/pii_redactor.py` | Detected PII tokens are replaced with deterministic placeholders and recorded in `redacted_entities`. |
| **FR-SEC-03** | **Prompt Injection Guardrail**: Inspect user/system messages for jailbreak, instruction-override, and system-prompt extraction patterns. | `security/injection_guard.py` | High-risk injection payloads are blocked prior to rate limiting and LLM execution with `blocked_reason="prompt_injection_detected"`. |

### Sub-Group 5: SaaS Control Plane, Persistence & Frontend (`backend/app/saas/`, `frontend/`)

| ID | Requirement | Target Module | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-SAAS-01** | **BCNF-Normalized PostgreSQL Schema**: Persist `Organization`, `Project`, `ApiKey`, `RequestLog`, `CacheMetadata`, and `CircuitBreakerEvent` via async SQLAlchemy. | `saas/models.py`, `saas/database.py` | Schema enforces foreign keys, uniqueness, and zero plaintext API key storage. |
| **FR-SAAS-02** | **Project & API Key Management API**: Provide CRUD endpoints for projects and API key issuance (displaying raw key once at creation). | `saas/routes_projects.py` | `POST /api/v1/projects` and key issuance endpoints return valid JSON and store only prefix + salted hash. |
| **FR-SAAS-03** | **Async Telemetry & Cost-Savings Analytics API**: Log every gateway transaction asynchronously and serve aggregated cost, savings, cache-hit, and latency metrics. | `saas/routes_analytics.py` | `GET /api/v1/analytics/summary` returns accurate totals without slowing `POST /v1/chat/completions`. |
| **FR-SAAS-04** | **Next.js SaaS Console**: Provide a responsive TypeScript + Tailwind CSS dashboard displaying gateway health, pipeline state, and project analytics. | `frontend/` | Dashboard builds cleanly and fetches live `/health` and analytics endpoints. |

---

## 2. Non-Functional Requirements (NFR)

| ID | Metric / Constraint | Target Threshold | Primary Owner(s) | Verification Method |
| :--- | :--- | :--- | :--- | :--- |
| **NFR-01** | **Cache Hit Latency** | p95 cache hit latency **< 50 ms** (Tier-1 Exact and Tier-2 HNSW Semantic) | Sub-Group 2, Sub-Group 1 | `benchmarks/run_baselines.py` + Locust load tests |
| **NFR-02** | **Semantic Cache Precision** | False-positive cache error rate **< 2%** on adversarial/negated intent benchmarks | Sub-Group 2 | `benchmarks/dataset.jsonl` evaluation harness |
| **NFR-03** | **Rate Limiter Concurrency Integrity** | **0 leaked tokens** under **200 concurrent threads/coroutines** | Sub-Group 1 | Concurrent stress test in `backend/tests/load/` & `integration/` |
| **NFR-04** | **Automated Test Coverage** | **>= 85% statement coverage** across `backend/app/` | All Sub-Groups (1–5) | CI pipeline (`pytest --cov=app`) |
