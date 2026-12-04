# TokenShield System Architecture

## 1. Architectural Principles

TokenShield is designed around **Clean Architecture**, **Contract-First Development**, and **Parallel Sub-Group Isolation**:

- **100% Free & Open-Source Stack**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), PostgreSQL 16, Redis 7, `hnswlib`, `sentence-transformers`, Next.js (TypeScript + Tailwind CSS), `pytest`, `ruff`, `locust`, and `hypothesis`.
- **Immutable Inter-Module Contracts**: All cross-module state flows through frozen Pydantic v2 models defined in `backend/app/schemas/gateway.py` (`ChatCompletionRequest`, `ChatCompletionResponse`, `GatewayContext`). Modules never mutate shared state in place; each stage produces a new `GatewayContext` via `model_copy(update=...)`.
- **Zero-Conflict Directory Ownership**: Each of the 5 sub-groups owns an isolated Python package under `backend/app/` (and `frontend/` for Sub-Group 5), communicating strictly through typed async interfaces.

---

## 2. Frozen Middleware Pipeline Order

The request execution order in `POST /v1/chat/completions` (`backend/app/gateway/proxy.py`) is **frozen** across all phases of the project:

```text
1. Auth & Security Guardrails
   -> 2. Atomic Token-Bucket Rate Limiter
   -> 3. Semantic Loop Detector
   -> 4. Tier-1 Exact Cache
   -> 5. Tier-2 HNSW Semantic Cache & Intent Verifier
   -> 6. Circuit Breaker & Provider Failover
   -> 7. Async PostgreSQL Telemetry Log
```

### Pipeline Stage Responsibilities

| Stage | Module(s) | Sub-Group | Input -> Output / Side Effects | Short-Circuit Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **1. Auth & Security Guardrails** | `security/auth.py`, `security/pii_redactor.py`, `security/injection_guard.py` | Sub-Group 4 | Validates Bearer API key (salted SHA-256), redacts PII from prompt messages, scans for prompt injection | `401 Unauthorized` (bad key) or `400/403` (injection blocked) |
| **2. Atomic Token-Bucket Rate Limiter** | `gateway/rate_limiter.py` | Sub-Group 1 | Executes atomic Redis Lua token-bucket check scoped by project/API key | `429 Too Many Requests` (`Retry-After` header) |
| **3. Semantic Loop Detector** | `resilience/loop_detector.py` | Sub-Group 3 | Inspects session history (`session_id`) for repetitive agentic loops | `429` / `400` with `blocked_reason="semantic_loop_detected"` |
| **4. Tier-1 Exact Cache** | `cache/exact_cache.py` | Sub-Group 2 | Normalized SHA-256 prompt+model+project key lookup in Redis | Returns cached `ChatCompletionResponse` (`cache_tier="exact"`) |
| **5. Tier-2 HNSW Semantic Cache & Intent Verifier** | `cache/vector_index.py`, `cache/intent_verifier.py` | Sub-Group 2 | Encodes prompt, searches tenant-scoped `hnswlib` index, verifies intent equivalence before accepting hit | Returns cached `ChatCompletionResponse` (`cache_tier="semantic"`) |
| **6. Circuit Breaker & Provider Failover** | `resilience/circuit_breaker.py`, `resilience/anomaly.py`, `gateway/providers.py` | Sub-Group 3 & 1 | Checks project budget anomaly & provider circuit state (`CLOSED`/`OPEN`/`HALF_OPEN`), routes to primary or fallback LLM | `503 Service Unavailable` or `402` budget cap exceeded |
| **7. Async PostgreSQL Telemetry Log** | `saas/database.py`, `saas/models.py` | Sub-Group 5 | Non-blocking background write to `request_logs` (latency, cost, savings, cache metadata) | Always executes via FastAPI `BackgroundTasks` |

---

## 3. Clean Architecture Layering

```text
+-------------------------------------------------------------------+
|  Presentation / Transport Layer                                   |
|  - FastAPI Routers (proxy.py, routes_projects.py,                 |
|    routes_analytics.py, main.py)                                  |
|  - Next.js App Router Dashboard (frontend/)                       |
+-------------------------------------------------------------------+
                                 |
                                 v
+-------------------------------------------------------------------+
|  Domain Contracts (Frozen Interfaces)                             |
|  - backend/app/schemas/gateway.py                                 |
|    (ChatCompletionRequest, ChatCompletionResponse, GatewayContext)|
+-------------------------------------------------------------------+
                                 |
          +----------------------+----------------------+
          v                      v                      v
+-------------------+  +-------------------+  +---------------------+
| Gateway &         |  | Cache &           |  | Resilience &        |
| Security Services |  | Intent Engine     |  | Anomaly Control     |
| (Sub-Group 1 & 4) |  | (Sub-Group 2)     |  | (Sub-Group 3)       |
+-------------------+  +-------------------+  +---------------------+
                                 |
                                 v
+-------------------------------------------------------------------+
|  Infrastructure / Persistence Layer (Sub-Group 5 + External)      |
|  - PostgreSQL 16 (asyncpg + SQLAlchemy BCNF models)               |
|  - Redis 7 (Lua rate limit, exact cache, circuit state)           |
|  - Upstream HTTP Providers (httpx + mock_llm)                     |
+-------------------------------------------------------------------+
```

---

## 4. Sub-Group Ownership & Parallel Workflow

1. **Sub-Group 1 (`backend/app/gateway/`)**: Owns `proxy.py`, `rate_limiter.py`, `providers.py`. Must preserve the frozen pipeline call order in `proxy.py` and never embed cache/resilience/security business logic directly inside `proxy.py`.
2. **Sub-Group 2 (`backend/app/cache/`)**: Owns `exact_cache.py`, `vector_index.py`, `intent_verifier.py`. Must scope all cache keys and HNSW vectors by `project_id` to prevent cross-tenant data leakage.
3. **Sub-Group 3 (`backend/app/resilience/`)**: Owns `loop_detector.py`, `circuit_breaker.py`, `anomaly.py`. Tests against `mock_llm/server.py` simulated `429` and `500` modes.
4. **Sub-Group 4 (`backend/app/security/`)**: Owns `auth.py`, `pii_redactor.py`, `injection_guard.py`. Ensures plaintext API keys are never persisted or logged.
5. **Sub-Group 5 (`backend/app/saas/`, `frontend/`)**: Owns PostgreSQL schema (`models.py`), async DB session management (`database.py`), management/analytics routes, and the Next.js UI.

Changes to `backend/app/schemas/gateway.py` or `backend/app/main.py` require Project Coordinator review to guarantee zero merge conflicts.
