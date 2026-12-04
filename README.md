# TokenShield

**A High-Concurrency LLM API Gateway with Intent-Verified Semantic Caching, Loop Detection, and Cost-Anomaly Circuit Breaking.**

TokenShield is an OpenAI-compatible reverse proxy (`POST /v1/chat/completions`) built on a **100% free and open-source stack**. It protects LLM-powered applications and autonomous agents from runaway costs, repetitive prompt loops, upstream outages, PII leakage, and prompt injection while cutting latency and token spend through two-tier semantic caching.

---

## Documentation

* **[Software Requirements Specification (`docs/SRS.md`)](docs/SRS.md)** — Functional requirements (`FR-GW-01..03`, `FR-CACHE-01..04`, `FR-RES-01..03`, `FR-SEC-01..03`, `FR-SAAS-01..04`) and measurable NFR targets (`NFR-01..04`).
* **[System Architecture (`docs/ARCHITECTURE.md`)](docs/ARCHITECTURE.md)** — Clean Architecture layers, frozen pipeline specification, and inter-module contracts.
* **[STRIDE Threat Model (`docs/STRIDE_THREAT_MODEL.md`)](docs/STRIDE_THREAT_MODEL.md)** — Security threat matrix mapped to sub-group mitigations.

---

## Tech Stack (100% Free & Open-Source)

| Layer | Technology |
| :--- | :--- |
| **API Gateway & Mock LLM** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, `httpx` |
| **Persistence & Migrations** | PostgreSQL 16 (`postgres:16-alpine`), SQLAlchemy 2.0 (async), `asyncpg`, Alembic |
| **Caching & Vector Search** | Redis 7 (`redis:7-alpine`), `sentence-transformers`, `hnswlib`, `numpy` |
| **Security** | Salted/Peppered SHA-256 API key hashing, `passlib[bcrypt]` |
| **Frontend Console** | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS |
| **Testing, Lint & CI** | `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`, `hypothesis`, `locust`, GitHub Actions |

---

## Frozen Middleware Pipeline Order

Every request to `POST /v1/chat/completions` in [`backend/app/gateway/proxy.py`](backend/app/gateway/proxy.py) **must** traverse these 7 stages in exact order:

```text
1. Auth & Security Guardrails          (Sub-Group 4: security/)
   -> 2. Atomic Token-Bucket Limiter   (Sub-Group 1: gateway/rate_limiter.py)
   -> 3. Semantic Loop Detector        (Sub-Group 3: resilience/loop_detector.py)
   -> 4. Tier-1 Exact Cache            (Sub-Group 2: cache/exact_cache.py)
   -> 5. Tier-2 HNSW Semantic Cache    (Sub-Group 2: cache/vector_index.py + intent_verifier.py)
   -> 6. Circuit Breaker & Failover    (Sub-Group 3 & 1: resilience/ + gateway/providers.py)
   -> 7. Async PostgreSQL Telemetry    (Sub-Group 5: saas/database.py)
```

All cross-module state flows through **frozen Pydantic v2 models** in [`backend/app/schemas/gateway.py`](backend/app/schemas/gateway.py) (`ChatCompletionRequest`, `ChatCompletionResponse`, `GatewayContext`). Stages never mutate state in place—return a new context via `ctx.model_copy(update={...})`.

---

## 5-Subgroup Ownership & Parallel Team Workflow

Our 10-person team is split into 5 isolated sub-groups (2 developers each). **Only edit files inside your sub-group directory and its tests** so everyone can work in parallel with zero merge conflicts.

| Sub-Group | Owned Directory | Core Responsibilities | Requirements |
| :--- | :--- | :--- | :--- |
| **Sub-Group 1** | `backend/app/gateway/` | Reverse proxy, atomic Redis Lua token-bucket rate limiter, upstream routing & failover | `FR-GW-01..03`, `NFR-03` |
| **Sub-Group 2** | `backend/app/cache/` | Tier-1 SHA-256 Redis exact cache, Tier-2 tenant-scoped HNSW index, intent verification | `FR-CACHE-01..04`, `NFR-01`, `NFR-02` |
| **Sub-Group 3** | `backend/app/resilience/` | Agentic semantic loop detector, 3-state circuit breaker (`CLOSED/OPEN/HALF_OPEN`), cost-anomaly caps | `FR-RES-01..03` |
| **Sub-Group 4** | `backend/app/security/` | Salted SHA-256 Bearer auth, PII redactor, prompt injection guardrail | `FR-SEC-01..03` |
| **Sub-Group 5** | `backend/app/saas/` & `frontend/` | BCNF PostgreSQL ORM, Alembic migrations, project/API key CRUD, analytics API, Next.js UI | `FR-SAAS-01..04` |

### Team Git & Contract Rules
1. **Shared Frozen Files**: Do **not** modify `backend/app/schemas/gateway.py`, `backend/app/main.py`, or `docker-compose.yml` without Project Coordinator approval.
2. **Branch Naming**: Create feature branches per sub-group, e.g. `feat/sg1-token-bucket`, `feat/sg2-hnsw-cache`, `feat/sg3-circuit-breaker`, `feat/sg4-pii-redactor`, `feat/sg5-alembic-ui`.
3. **CI Gate**: Every push and PR runs `ruff check .` and `pytest --cov=app` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Target `>= 85%` coverage (`NFR-04`).

---

## Repository Structure

```text
TokenShield-Capstone/
├── .github/workflows/ci.yml        # GitHub Actions CI (ruff + pytest coverage)
├── docker-compose.yml              # Infrastructure-only Docker (PostgreSQL 16 + Redis 7)
├── .env.example                    # Template environment variables (copy to .env)
├── docs/
│   ├── SRS.md                      # Functional & Non-Functional Requirements
│   ├── ARCHITECTURE.md             # Frozen pipeline & Clean Architecture spec
│   └── STRIDE_THREAT_MODEL.md      # Security threat model
├── backend/
│   ├── requirements.txt            # Python dependencies
│   ├── pyproject.toml              # Ruff & Pytest configuration
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, lifespan, GET /health
│   │   ├── config.py               # Pydantic Settings (reads ../.env and .env)
│   │   ├── schemas/gateway.py      # Frozen Pydantic v2 contracts
│   │   ├── gateway/                # Sub-Group 1
│   │   ├── cache/                  # Sub-Group 2
│   │   ├── resilience/             # Sub-Group 3
│   │   ├── security/               # Sub-Group 4
│   │   └── saas/                   # Sub-Group 5
│   └── tests/
│       ├── unit/                   # Fast unit tests
│       ├── integration/            # End-to-end gateway + mock_llm tests
│       ├── fuzz/                   # Hypothesis property/fuzz tests
│       └── load/                   # Locust concurrency & load tests
├── mock_llm/
│   └── server.py                   # Deterministic Mock LLM (port 8001; normal, 429, 500)
├── benchmarks/
│   ├── dataset.jsonl               # Evaluation pairs (paraphrases, negations, PII)
│   └── run_baselines.py            # Latency & false-positive benchmark runner
└── frontend/                       # Next.js TypeScript + Tailwind CSS console (port 3000)
```

---

## Local Development Setup & Running Instructions

Our development workflow runs **PostgreSQL and Redis in Docker**, while **`mock_llm`, `backend`, and `frontend` run natively on `localhost`** for fast hot-reload debugging.

### Prerequisites
* **Python 3.12** (recommended via `uv` or `pyenv`)
* **Node.js 20+** and **npm**
* **Docker** & **Docker Compose** (`docker compose`)

### Step 1: Configure `.env` & Start Infrastructure (Postgres + Redis)

```bash
git clone git@github.com:TeamSWE/TokenShield-Capstone.git
cd TokenShield-Capstone

# Create local environment file (already pre-configured for localhost + Docker infra)
cp .env.example .env

# Start PostgreSQL (port 5432) and Redis (port 6379)
docker compose up -d
docker compose ps
```

### Step 2: Set Up the Backend Python Environment

Using **`uv`** (fastest):
```bash
uv venv backend/.venv --python 3.12
uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
```

Or using standard **`python3.12 -m venv`**:
```bash
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
```

### Step 3: Run the Application Services (3 Terminals)

**Terminal 1 — Deterministic Mock LLM (`http://localhost:8001`):**
```bash
backend/.venv/bin/uvicorn mock_llm.server:app --host 0.0.0.0 --port 8001 --reload
```

**Terminal 2 — TokenShield Gateway Backend (`http://localhost:8000`):**
```bash
cd backend
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 3 — Frontend SaaS Console (`http://localhost:3000`):**
```bash
cd frontend
npm install
npm run dev
```

### Key Local URLs
* **Gateway Swagger Docs**: `http://localhost:8000/docs`
* **Gateway Health (Postgres + Redis)**: `http://localhost:8000/health`
* **Mock LLM Health**: `http://localhost:8001/health`
* **Frontend Console**: `http://localhost:3000`

---

## Verification, Linting & Testing

### 1. Run Linter & Automated Tests
```bash
# Lint backend, mock_llm, and benchmarks
backend/.venv/bin/ruff check mock_llm benchmarks
cd backend && .venv/bin/ruff check .

# Run full pytest suite with coverage
cd backend && .venv/bin/pytest --cov=app --cov-report=term-missing
```

### 2. Smoke-Test Live Endpoints
```bash
# Check Postgres + Redis connectivity via Gateway
curl -i http://localhost:8000/health

# Normal OpenAI-compatible pass-through request
curl -s http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Hello TokenShield"}],"session_id":"demo-1"}'

# Simulate upstream HTTP 429 / 500 failures (for Sub-Group 3 Circuit Breaker)
curl -i http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "X-Mock-Mode: 429" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Trigger 429"}]}'

curl -i http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "X-Mock-Mode: 500" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Trigger 500"}]}'
```

### 3. Run Baseline Benchmarks & Frontend Build Check
```bash
# Latency & cache precision baseline
backend/.venv/bin/python benchmarks/run_baselines.py --gateway-url http://localhost:8000

# Frontend TypeScript & Next.js production build check
cd frontend && npm run build
```
