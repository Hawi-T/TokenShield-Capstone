"""Reproducible 3-baseline benchmark runner for TokenShield.

Compares three configurations on the same labeled dataset (`benchmarks/dataset.jsonl`)
using the real `SemanticVectorIndex`, `IntentVerifier`, and `estimate_cost_usd()`
from `backend/app/`, plus real HTTP calls to the local mock LLM server:

1. No Cache          — every query goes directly to the upstream mock LLM.
2. Naive Cosine      — `SemanticVectorIndex` (cosine threshold 0.88, offline BLAKE2b
                       encoder) with intent verification bypassed from this script.
3. TokenShield       — the same `SemanticVectorIndex` with real `IntentVerifier`.

Outputs written to `--output-dir` (default `benchmarks/results/`):
- `results.json`
- `results.csv`
- `results.md`
- `latency_comparison.png`
- `hit_rate_vs_fpr.png`
- `cost_savings.png`
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import random
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_DATASET_PATH = Path(__file__).with_name("dataset.jsonl")
DEFAULT_OUTPUT_DIR = Path(__file__).with_name("results")
DEFAULT_MOCK_LLM_URL = "http://localhost:8001"
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_THRESHOLD = 0.88
DEFAULT_MOCK_LATENCY_MS = 200
DEFAULT_SEED = 42
DEFAULT_CONCURRENCY = 25

@dataclass(frozen=True)
class _BackendComponents:
    intent_verifier_cls: type[Any]
    vector_index_cls: type[Any]
    estimate_cost_usd: Any
    chat_choice_cls: type[Any]
    chat_completion_request_cls: type[Any]
    chat_completion_response_cls: type[Any]
    chat_message_cls: type[Any]
    gateway_context_cls: type[Any]
    tokenshield_meta_cls: type[Any]
    usage_info_cls: type[Any]


_BACKEND_CACHE: _BackendComponents | None = None


def _get_backend() -> _BackendComponents:
    global _BACKEND_CACHE
    if _BACKEND_CACHE is not None:
        return _BACKEND_CACHE
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.cache.intent_verifier import IntentVerifier
    from app.cache.vector_index import SemanticVectorIndex
    from app.gateway.providers import estimate_cost_usd
    from app.schemas.gateway import (
        ChatChoice,
        ChatCompletionRequest,
        ChatCompletionResponse,
        ChatMessage,
        GatewayContext,
        TokenShieldMeta,
        UsageInfo,
    )

    _BACKEND_CACHE = _BackendComponents(
        intent_verifier_cls=IntentVerifier,
        vector_index_cls=SemanticVectorIndex,
        estimate_cost_usd=estimate_cost_usd,
        chat_choice_cls=ChatChoice,
        chat_completion_request_cls=ChatCompletionRequest,
        chat_completion_response_cls=ChatCompletionResponse,
        chat_message_cls=ChatMessage,
        gateway_context_cls=GatewayContext,
        tokenshield_meta_cls=TokenShieldMeta,
        usage_info_cls=UsageInfo,
    )
    return _BACKEND_CACHE


POSITIVE_CATEGORIES = frozenset({"exact_repeat", "paraphrase", "pii_guard"})
NEGATIVE_CATEGORIES = frozenset({"negated_intent", "entity_swap", "numeric_diff"})


class _BypassIntentVerifier:
    """No-op verifier used only for the Naive Cosine Cache baseline."""

    async def verify(
        self,
        ctx: Any,
        candidate_prompt: str,
        similarity_score: float,
    ) -> tuple[bool, float]:
        del ctx, candidate_prompt
        return True, similarity_score


@dataclass(frozen=True)
class BenchmarkConfig:
    dataset_path: Path
    dataset_sha256: str
    output_dir: Path
    mock_llm_url: str
    model: str
    threshold: float
    mock_latency_ms: int
    seed: int
    limit: int | None
    concurrency: int
    embedding_mode: str = "blake2b_ngram_offline (use_sentence_transformer=False)"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_dataset(path: Path, seed: int, limit: int | None) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))

    rng = random.Random(seed)
    rng.shuffle(records)

    if limit is not None:
        if limit < 1:
            raise ValueError("--limit must be >= 1")
        records = records[:limit]
    return records


def _make_context(prompt: str, model: str, project_id: str) -> Any:
    backend = _get_backend()
    req = backend.chat_completion_request_cls(
        model=model,
        messages=(backend.chat_message_cls(role="user", content=prompt),),
        temperature=0.0,
    )
    ctx = backend.gateway_context_cls.from_request(req)
    return ctx.model_copy(update={"project_id": project_id})


def _raw_to_completion_response(raw: dict[str, Any], model: str) -> tuple[Any, float]:
    backend = _get_backend()
    usage_raw = raw.get("usage", {})
    prompt_tokens = int(usage_raw.get("prompt_tokens", 0))
    completion_tokens = int(usage_raw.get("completion_tokens", 0))
    total_tokens = int(usage_raw.get("total_tokens", prompt_tokens + completion_tokens))
    model_name = str(raw.get("model", model))
    cost_usd = backend.estimate_cost_usd(model_name, prompt_tokens, completion_tokens)

    choices = tuple(
        backend.chat_choice_cls(
            index=int(c.get("index", idx)),
            message=backend.chat_message_cls(
                role=c["message"]["role"],
                content=c["message"]["content"],
                name=c["message"].get("name"),
            ),
            finish_reason=c.get("finish_reason", "stop"),
        )
        for idx, c in enumerate(raw.get("choices", []))
    )

    response = backend.chat_completion_response_cls(
        id=str(raw.get("id", "chatcmpl-bench")),
        created=int(raw.get("created", 0)),
        model=model_name,
        choices=choices,
        usage=backend.usage_info_cls(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        ),
        tokenshield_meta=backend.tokenshield_meta_cls(
            cache_hit=False,
            cache_tier="none",
            similarity_score=None,
            latency_ms=0.0,
            cost_usd=cost_usd,
            saved_usd=0.0,
            blocked_reason=None,
            provider_used="mock_llm",
        ),
    )
    return response, cost_usd


async def _check_mock_health(mock_llm_url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{mock_llm_url.rstrip('/')}/health")
            return resp.status_code == 200
    except httpx.HTTPError:
        return False


def _extract_port(mock_llm_url: str) -> int:
    parsed = httpx.URL(mock_llm_url)
    if parsed.port is not None:
        return parsed.port
    return 443 if parsed.scheme == "https" else 80


async def ensure_mock_llm_running(mock_llm_url: str) -> asyncio.subprocess.Process | None:
    if await _check_mock_health(mock_llm_url):
        return None

    parsed = httpx.URL(mock_llm_url)
    if parsed.host not in {"localhost", "127.0.0.1", "0.0.0.0"}:
        raise RuntimeError(
            f"Mock LLM server is unreachable at {mock_llm_url}. "
            "Start it with: backend/.venv/bin/uvicorn mock_llm.server:app --host 0.0.0.0 --port 8001"
        )

    port = _extract_port(mock_llm_url)
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "mock_llm.server:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(REPO_ROOT),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    for _ in range(50):
        if proc.returncode is not None:
            raw_err = await proc.stderr.read() if proc.stderr is not None else b""
            stderr_text = raw_err.decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Failed to start mock LLM server automatically: {stderr_text or 'unknown error'}\n"
                "Start it manually with: "
                f"backend/.venv/bin/uvicorn mock_llm.server:app --host 0.0.0.0 --port {port}"
            )
        if await _check_mock_health(mock_llm_url):
            return proc
        await asyncio.sleep(0.2)

    proc.terminate()
    await proc.wait()
    raise RuntimeError(
        f"Timed out waiting for mock LLM server at {mock_llm_url}. "
        f"Start it manually with: "
        f"backend/.venv/bin/uvicorn mock_llm.server:app --host 0.0.0.0 --port {port}"
    )


async def _call_mock_llm(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    prompt: str,
    model: str,
    mock_latency_ms: int,
) -> tuple[dict[str, Any], float]:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "stream": False,
    }
    headers = {"X-Mock-Latency-Ms": str(mock_latency_ms)}
    async with semaphore:
        start = time.perf_counter()
        resp = await client.post("/v1/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        elapsed_ms = (time.perf_counter() - start) * 1000.0
    return resp.json(), elapsed_ms


async def _fetch_prompts_concurrently(
    client: httpx.AsyncClient,
    prompts: list[str],
    model: str,
    mock_latency_ms: int,
    concurrency: int,
) -> list[tuple[dict[str, Any], float]]:
    semaphore = asyncio.Semaphore(max(1, concurrency))
    tasks = [
        _call_mock_llm(client, semaphore, prompt, model, mock_latency_ms)
        for prompt in prompts
    ]
    return await asyncio.gather(*tasks)


def _build_baseline_metrics(
    baseline_key: str,
    baseline_name: str,
    description: str,
    records: list[dict[str, Any]],
    query_hits: list[bool],
    query_latencies_ms: list[float],
    query_costs_usd: list[float],
    seed_cost_usd: float,
    no_cache_query_cost_usd: float,
) -> dict[str, Any]:
    total_queries = len(records)
    hits = sum(1 for h in query_hits if h)
    positive_total = 0
    negative_total = 0
    true_positives = 0
    false_positives = 0
    false_positive_savings_usd = 0.0

    cat_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "total": 0,
            "expected_match": False,
            "hits": 0,
            "misses": 0,
            "true_positives": 0,
            "false_positives": 0,
            "false_negatives": 0,
            "true_negatives": 0,
            "cost_usd": 0.0,
            "saved_usd": 0.0,
            "latencies_ms": [],
        }
    )

    for rec, hit, latency_ms, cost_usd in zip(
        records, query_hits, query_latencies_ms, query_costs_usd, strict=True
    ):
        cat = str(rec["category"])
        expected = bool(rec["expected_intent_match"])
        # Recompute counterfactual upstream cost if this query was a cache hit
        st = cat_stats[cat]
        st["total"] += 1
        st["expected_match"] = expected
        st["latencies_ms"].append(latency_ms)
        if hit:
            st["hits"] += 1
        else:
            st["misses"] += 1
            st["cost_usd"] += cost_usd

        if expected:
            positive_total += 1
            if hit:
                true_positives += 1
                st["true_positives"] += 1
            else:
                st["false_negatives"] += 1
        else:
            negative_total += 1
            if hit:
                false_positives += 1
                st["false_positives"] += 1
            else:
                st["true_negatives"] += 1

    # Compute exact per-category savings using no-cache query cost injected below via baseline comparison
    lat_arr = np.asarray(query_latencies_ms, dtype=np.float64)
    p50_ms = float(np.percentile(lat_arr, 50)) if lat_arr.size else 0.0
    p95_ms = float(np.percentile(lat_arr, 95)) if lat_arr.size else 0.0
    mean_ms = float(np.mean(lat_arr)) if lat_arr.size else 0.0

    total_query_cost_usd = sum(query_costs_usd)
    cost_savings_usd = no_cache_query_cost_usd - total_query_cost_usd
    cost_savings_pct = (
        (cost_savings_usd / no_cache_query_cost_usd) * 100.0
        if no_cache_query_cost_usd > 0.0
        else 0.0
    )

    total_with_seed_cost_usd = total_query_cost_usd + seed_cost_usd
    no_cache_with_seed_usd = no_cache_query_cost_usd + seed_cost_usd
    savings_with_seed_pct = (
        ((no_cache_with_seed_usd - total_with_seed_cost_usd) / no_cache_with_seed_usd) * 100.0
        if no_cache_with_seed_usd > 0.0
        else 0.0
    )

    per_category: dict[str, dict[str, Any]] = {}
    for cat in sorted(cat_stats.keys()):
        st = cat_stats[cat]
        cat_lat = np.asarray(st["latencies_ms"], dtype=np.float64)
        total = int(st["total"])
        per_category[cat] = {
            "total": total,
            "expected_intent_match": bool(st["expected_match"]),
            "hits": int(st["hits"]),
            "misses": int(st["misses"]),
            "hit_rate": round(st["hits"] / total, 6) if total else 0.0,
            "true_positives": int(st["true_positives"]),
            "false_positives": int(st["false_positives"]),
            "false_negatives": int(st["false_negatives"]),
            "true_negatives": int(st["true_negatives"]),
            "p50_latency_ms": round(float(np.percentile(cat_lat, 50)), 3) if cat_lat.size else 0.0,
            "p95_latency_ms": round(float(np.percentile(cat_lat, 95)), 3) if cat_lat.size else 0.0,
            "query_cost_usd": round(float(st["cost_usd"]), 8),
        }

    return {
        "key": baseline_key,
        "name": baseline_name,
        "description": description,
        "total_queries": total_queries,
        "positive_pairs": positive_total,
        "negative_pairs": negative_total,
        "cache_hits": hits,
        "cache_misses": total_queries - hits,
        "hit_rate": round(hits / total_queries, 6) if total_queries else 0.0,
        "hit_rate_pct": round((hits / total_queries) * 100.0, 2) if total_queries else 0.0,
        "true_positives": true_positives,
        "true_positive_rate": round(true_positives / positive_total, 6) if positive_total else 0.0,
        "true_positive_rate_pct": round((true_positives / positive_total) * 100.0, 2)
        if positive_total
        else 0.0,
        "false_positives": false_positives,
        "false_positive_rate": round(false_positives / negative_total, 6) if negative_total else 0.0,
        "false_positive_rate_pct": round((false_positives / negative_total) * 100.0, 2)
        if negative_total
        else 0.0,
        "wrong_answer_warning": false_positives > 0,
        "false_positive_savings_usd": round(false_positive_savings_usd, 8),
        "p50_latency_ms": round(p50_ms, 3),
        "p95_latency_ms": round(p95_ms, 3),
        "mean_latency_ms": round(mean_ms, 3),
        "seed_cost_usd": round(seed_cost_usd, 8),
        "total_cost_usd": round(total_query_cost_usd, 8),
        "total_cost_with_seed_usd": round(total_with_seed_cost_usd, 8),
        "cost_savings_usd": round(cost_savings_usd, 8),
        "cost_savings_pct": round(cost_savings_pct, 2),
        "cost_savings_with_seed_pct": round(savings_with_seed_pct, 2),
        "per_category": per_category,
    }


def _attach_exact_savings(
    metrics: dict[str, Any],
    records: list[dict[str, Any]],
    query_hits: list[bool],
    no_cache_query_costs_usd: list[float],
) -> dict[str, Any]:
    """Compute exact USD savings broken into valid hits vs false-positive (wrong) hits."""
    valid_saved_usd = 0.0
    fp_saved_usd = 0.0
    cat_saved: dict[str, float] = defaultdict(float)

    for rec, hit, baseline_cost in zip(records, query_hits, no_cache_query_costs_usd, strict=True):
        if not hit:
            continue
        cat = str(rec["category"])
        cat_saved[cat] += baseline_cost
        if rec["expected_intent_match"]:
            valid_saved_usd += baseline_cost
        else:
            fp_saved_usd += baseline_cost

    updated = dict(metrics)
    updated["valid_cache_savings_usd"] = round(valid_saved_usd, 8)
    updated["false_positive_savings_usd"] = round(fp_saved_usd, 8)
    per_cat = updated["per_category"]
    for cat, stats in per_cat.items():
        stats["saved_usd"] = round(cat_saved.get(cat, 0.0), 8)
    return updated


async def _run_no_cache_baseline(
    client: httpx.AsyncClient,
    records: list[dict[str, Any]],
    cfg: BenchmarkConfig,
) -> tuple[dict[str, Any], list[float], float]:
    print("[1/3] Running baseline: No Cache ...")
    seed_raw = await _fetch_prompts_concurrently(
        client,
        [str(r["prompt"]) for r in records],
        cfg.model,
        cfg.mock_latency_ms,
        cfg.concurrency,
    )
    seed_cost_usd = sum(_raw_to_completion_response(raw, cfg.model)[1] for raw, _ in seed_raw)

    query_raw = await _fetch_prompts_concurrently(
        client,
        [str(r["pair_prompt"]) for r in records],
        cfg.model,
        cfg.mock_latency_ms,
        cfg.concurrency,
    )

    query_hits: list[bool] = [False] * len(records)
    query_latencies_ms: list[float] = []
    query_costs_usd: list[float] = []
    for raw, elapsed_ms in query_raw:
        _, cost_usd = _raw_to_completion_response(raw, cfg.model)
        query_latencies_ms.append(elapsed_ms)
        query_costs_usd.append(cost_usd)

    no_cache_query_total = sum(query_costs_usd)
    metrics = _build_baseline_metrics(
        baseline_key="no_cache",
        baseline_name="No Cache",
        description="Every query calls the upstream mock LLM directly (zero caching).",
        records=records,
        query_hits=query_hits,
        query_latencies_ms=query_latencies_ms,
        query_costs_usd=query_costs_usd,
        seed_cost_usd=seed_cost_usd,
        no_cache_query_cost_usd=no_cache_query_total,
    )
    metrics = _attach_exact_savings(metrics, records, query_hits, query_costs_usd)
    return metrics, query_costs_usd, seed_cost_usd


async def _run_semantic_baseline(
    client: httpx.AsyncClient,
    records: list[dict[str, Any]],
    cfg: BenchmarkConfig,
    *,
    baseline_key: str,
    baseline_name: str,
    description: str,
    intent_verifier: Any,
    no_cache_query_costs_usd: list[float],
) -> dict[str, Any]:
    print(f"Running baseline: {baseline_name} ...")
    backend = _get_backend()
    # Fresh, isolated tenant index per baseline so zero state leaks between runs
    project_id = f"bench-{baseline_key}-seed{cfg.seed}"
    index = backend.vector_index_cls(
        intent_verifier=intent_verifier,
        similarity_threshold=cfg.threshold,
        use_sentence_transformer=False,
    )

    # Fetch upstream responses for all first prompts via mock LLM (bounded concurrency)
    seed_raw = await _fetch_prompts_concurrently(
        client,
        [str(r["prompt"]) for r in records],
        cfg.model,
        cfg.mock_latency_ms,
        cfg.concurrency,
    )

    seed_cost_usd = 0.0
    query_hits: list[bool] = []
    query_latencies_ms: list[float] = []
    query_costs_usd: list[float] = []
    miss_indices: list[int] = []
    miss_prompts: list[str] = []

    # Strictly preserve per-pair ordering: store prompt 1, then look up prompt 2
    for idx, (rec, (raw_seed, _)) in enumerate(zip(records, seed_raw, strict=True)):
        seed_resp, s_cost = _raw_to_completion_response(raw_seed, cfg.model)
        seed_cost_usd += s_cost

        ctx_store = _make_context(str(rec["prompt"]), cfg.model, project_id)
        await index.store(ctx_store, seed_resp)

        ctx_query = _make_context(str(rec["pair_prompt"]), cfg.model, project_id)
        t0 = time.perf_counter()
        result_ctx = await index.lookup(ctx_query)
        lookup_ms = (time.perf_counter() - t0) * 1000.0

        if result_ctx.cache_hit and result_ctx.cached_response is not None:
            query_hits.append(True)
            query_latencies_ms.append(lookup_ms)
            query_costs_usd.append(0.0)
        else:
            query_hits.append(False)
            query_latencies_ms.append(lookup_ms)
            query_costs_usd.append(0.0)
            miss_indices.append(idx)
            miss_prompts.append(str(rec["pair_prompt"]))

    # Dispatch all cache misses to the live mock LLM server with X-Mock-Latency-Ms
    if miss_prompts:
        miss_raw = await _fetch_prompts_concurrently(
            client,
            miss_prompts,
            cfg.model,
            cfg.mock_latency_ms,
            cfg.concurrency,
        )
        for idx, (raw_resp, upstream_ms) in zip(miss_indices, miss_raw, strict=True):
            _, m_cost = _raw_to_completion_response(raw_resp, cfg.model)
            query_latencies_ms[idx] += upstream_ms
            query_costs_usd[idx] = m_cost

    metrics = _build_baseline_metrics(
        baseline_key=baseline_key,
        baseline_name=baseline_name,
        description=description,
        records=records,
        query_hits=query_hits,
        query_latencies_ms=query_latencies_ms,
        query_costs_usd=query_costs_usd,
        seed_cost_usd=seed_cost_usd,
        no_cache_query_cost_usd=sum(no_cache_query_costs_usd),
    )
    return _attach_exact_savings(metrics, records, query_hits, no_cache_query_costs_usd)


def write_csv(path: Path, baselines: list[dict[str, Any]]) -> None:
    fieldnames = [
        "baseline",
        "total_queries",
        "cache_hits",
        "cache_misses",
        "hit_rate_pct",
        "true_positives",
        "true_positive_rate_pct",
        "false_positives",
        "false_positive_rate_pct",
        "wrong_answer_warning",
        "p50_latency_ms",
        "p95_latency_ms",
        "mean_latency_ms",
        "total_cost_usd",
        "cost_savings_usd",
        "valid_cache_savings_usd",
        "false_positive_savings_usd",
        "cost_savings_pct",
        "seed_cost_usd",
        "total_cost_with_seed_usd",
        "cost_savings_with_seed_pct",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for b in baselines:
            writer.writerow(
                {
                    "baseline": b["name"],
                    "total_queries": b["total_queries"],
                    "cache_hits": b["cache_hits"],
                    "cache_misses": b["cache_misses"],
                    "hit_rate_pct": b["hit_rate_pct"],
                    "true_positives": b["true_positives"],
                    "true_positive_rate_pct": b["true_positive_rate_pct"],
                    "false_positives": b["false_positives"],
                    "false_positive_rate_pct": b["false_positive_rate_pct"],
                    "wrong_answer_warning": b["wrong_answer_warning"],
                    "p50_latency_ms": b["p50_latency_ms"],
                    "p95_latency_ms": b["p95_latency_ms"],
                    "mean_latency_ms": b["mean_latency_ms"],
                    "total_cost_usd": b["total_cost_usd"],
                    "cost_savings_usd": b["cost_savings_usd"],
                    "valid_cache_savings_usd": b["valid_cache_savings_usd"],
                    "false_positive_savings_usd": b["false_positive_savings_usd"],
                    "cost_savings_pct": b["cost_savings_pct"],
                    "seed_cost_usd": b["seed_cost_usd"],
                    "total_cost_with_seed_usd": b["total_cost_with_seed_usd"],
                    "cost_savings_with_seed_pct": b["cost_savings_with_seed_pct"],
                }
            )


def _format_summary_lines(baselines: list[dict[str, Any]]) -> list[str]:
    header = (
        "| Baseline | Hit Rate | TPR (Pos) | FPR (Neg) | p50 (ms) | p95 (ms) "
        "| Query Cost | Savings (USD) | Savings (%) | Notes |"
    )
    sep = (
        "| :--- | ---: | ---: | ---: | ---: | ---: "
        "| ---: | ---: | ---: | :--- |"
    )
    lines = [header, sep]
    for b in baselines:
        note = (
            f"WRONG ANSWERS: {b['false_positives']} FP hits "
            f"(${b['false_positive_savings_usd']:.6f} saved on wrong answers)"
            if b["wrong_answer_warning"]
            else ("NFR-02 PASS (<2% FPR)" if b["key"] == "tokenshield" else "Baseline")
        )
        lines.append(
            f"| {b['name']} | {b['hit_rate_pct']:.2f}% | {b['true_positive_rate_pct']:.2f}% "
            f"| {b['false_positive_rate_pct']:.2f}% | {b['p50_latency_ms']:.2f} "
            f"| {b['p95_latency_ms']:.2f} | ${b['total_cost_usd']:.6f} "
            f"| ${b['cost_savings_usd']:.6f} | {b['cost_savings_pct']:.2f}% | {note} |"
        )
    return lines


def write_markdown(path: Path, payload: dict[str, Any]) -> None:
    cfg = payload["config"]
    baselines = payload["baselines"]
    lines: list[str] = [
        "# TokenShield 3-Baseline Benchmark Results",
        "",
        "## Reproducibility Config",
        "",
        (
            f"- **Dataset:** `{cfg['dataset_path']}` ({cfg['total_pairs']} pairs: "
            f"{cfg['positive_pairs']} positive, {cfg['negative_pairs']} negative)"
        ),
        f"- **Dataset SHA-256:** `{cfg['dataset_sha256']}`",
        f"- **Seed:** `{cfg['seed']}` (limit: `{cfg['limit']}`)",
        f"- **Model:** `{cfg['model']}`",
        f"- **Similarity threshold:** `{cfg['threshold']}`",
        f"- **Embedding mode:** `{cfg['embedding_mode']}`",
        f"- **Mock LLM URL / Latency:** `{cfg['mock_llm_url']}` / `{cfg['mock_latency_ms']} ms`",
        f"- **Concurrency (upstream HTTP):** `{cfg['concurrency']}`",
        "",
        "## Summary Comparison (Query Phase)",
        "",
        *_format_summary_lines(baselines),
        "",
        (
            "> **Note on cost savings & wrong answers:** False-positive cache hits still avoid an "
            "upstream call, so they count toward raw cost savings — but they return the **wrong answer**. "
            "Naive Cosine's high savings come primarily from unsafe false positives."
        ),
        "",
        (
            "> **Note on encoder recall:** Both semantic baselines use the default offline BLAKE2b "
            "word/trigram encoder (`use_sentence_transformer=False`). Exact repeats clear `0.88` cosine "
            "similarity, whereas heavily paraphrased prompts and unredacted PII pairs fall below `0.88` "
            "without a dense transformer encoder and Stage-1 PII redaction."
        ),
        "",
        "## Per-Category Breakdown",
        "",
        (
            "| Baseline | Category | Expected Match | Hits / Total | TP | FP | FN | TN "
            "| p50 (ms) | p95 (ms) | Saved (USD) |"
        ),
        "| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for b in baselines:
        for cat, st in b["per_category"].items():
            expected_label = "Yes" if st["expected_intent_match"] else "No"
            lines.append(
                f"| {b['name']} | `{cat}` | {expected_label} | {st['hits']}/{st['total']} "
                f"| {st['true_positives']} | {st['false_positives']} | {st['false_negatives']} "
                f"| {st['true_negatives']} | {st['p50_latency_ms']:.2f} | {st['p95_latency_ms']:.2f} "
                f"| ${st['saved_usd']:.6f} |"
            )

    lines.extend(
        [
            "",
            "## Generated Artifacts",
            "",
            "- `results.json` — full configuration, summary metrics, and per-category breakdown",
            "- `results.csv` — one row per baseline",
            "- `results.md` — this report",
            "- `latency_comparison.png` — p50 / p95 query latency by baseline",
            "- `hit_rate_vs_fpr.png` — cache hit rate vs. false-positive rate (with 2% NFR-02 limit)",
            "- `cost_savings.png` — valid vs. false-positive cost savings (USD and %) by baseline",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def _style_axis(ax: plt.Axes) -> None:
    ax.set_facecolor("#0f172a")
    ax.grid(axis="y", color="#334155", linestyle="--", linewidth=0.7, alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#475569")
    ax.tick_params(colors="#cbd5e1", labelsize=9)


def generate_charts(output_dir: Path, baselines: list[dict[str, Any]]) -> None:
    names = [b["name"] for b in baselines]
    x = np.arange(len(names))
    width = 0.34

    # 1. Latency (p50 / p95)
    fig, ax = plt.subplots(figsize=(8.2, 4.8), facecolor="#020617")
    _style_axis(ax)
    p50_vals = [b["p50_latency_ms"] for b in baselines]
    p95_vals = [b["p95_latency_ms"] for b in baselines]
    b1 = ax.bar(x - width / 2, p50_vals, width, label="p50 Latency (ms)", color="#38bdf8")
    b2 = ax.bar(x + width / 2, p95_vals, width, label="p95 Latency (ms)", color="#818cf8")
    ax.bar_label(b1, fmt="%.1f", color="#e2e8f0", fontsize=8, padding=3)
    ax.bar_label(b2, fmt="%.1f", color="#e2e8f0", fontsize=8, padding=3)
    ax.set_title("Query Latency by Baseline (p50 vs p95)", color="#f8fafc", fontsize=13, pad=12)
    ax.set_ylabel("Latency (ms)", color="#cbd5e1", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(names, color="#f1f5f9", fontsize=10)
    ax.legend(facecolor="#1e293b", edgecolor="#475569", labelcolor="#f1f5f9", fontsize=9)
    fig.tight_layout()
    fig.savefig(output_dir / "latency_comparison.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)

    # 2. Hit Rate vs False-Positive Rate
    fig, ax = plt.subplots(figsize=(8.2, 4.8), facecolor="#020617")
    _style_axis(ax)
    hit_vals = [b["hit_rate_pct"] for b in baselines]
    fpr_vals = [b["false_positive_rate_pct"] for b in baselines]
    b1 = ax.bar(x - width / 2, hit_vals, width, label="Cache Hit Rate (%)", color="#22c55e")
    b2 = ax.bar(x + width / 2, fpr_vals, width, label="False-Positive Rate (%)", color="#ef4444")
    ax.axhline(2.0, color="#facc15", linestyle="--", linewidth=1.3, label="NFR-02 Ceiling (2.0% FPR)")
    ax.bar_label(b1, fmt="%.1f%%", color="#e2e8f0", fontsize=8, padding=3)
    ax.bar_label(b2, fmt="%.1f%%", color="#e2e8f0", fontsize=8, padding=3)
    ax.set_ylim(0, max(100.0, max(hit_vals + fpr_vals + [10.0]) * 1.15))
    ax.set_title(
        "Cache Hit Rate vs. False-Positive Rate by Baseline",
        color="#f8fafc",
        fontsize=13,
        pad=12,
    )
    ax.set_ylabel("Percentage (%)", color="#cbd5e1", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(names, color="#f1f5f9", fontsize=10)
    ax.legend(facecolor="#1e293b", edgecolor="#475569", labelcolor="#f1f5f9", fontsize=9)
    fig.tight_layout()
    fig.savefig(output_dir / "hit_rate_vs_fpr.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)

    # 3. Cost Savings (Valid vs False-Positive Wrong-Answer Savings)
    fig, ax = plt.subplots(figsize=(8.2, 4.8), facecolor="#020617")
    _style_axis(ax)
    valid_usd = np.asarray([b["valid_cache_savings_usd"] for b in baselines], dtype=np.float64)
    fp_usd = np.asarray([b["false_positive_savings_usd"] for b in baselines], dtype=np.float64)
    pct_vals = [b["cost_savings_pct"] for b in baselines]

    ax.bar(x, valid_usd, width=0.5, label="Valid Cache Savings (USD)", color="#10b981")
    ax.bar(
        x,
        fp_usd,
        width=0.5,
        bottom=valid_usd,
        label="Wrong-Answer Savings (FP Hits, USD)",
        color="#f97316",
        hatch="//",
        edgecolor="#020617",
    )
    totals = valid_usd + fp_usd
    for xi, total, pct, fp in zip(x, totals, pct_vals, fp_usd, strict=True):
        label = f"${total:.5f}\n({pct:.1f}%)"
        if fp > 0:
            label += "\n[includes FP]"
        ax.text(
            xi,
            total + max(float(np.max(totals)) * 0.02, 0.0001),
            label,
            ha="center",
            va="bottom",
            color="#e2e8f0",
            fontsize=8,
        )
    ymax = max(float(np.max(totals)) * 1.32, 0.005)
    ax.set_ylim(0, ymax)
    ax.set_title(
        "Query Cost Savings by Baseline (Valid vs. Wrong-Answer FP)",
        color="#f8fafc",
        fontsize=12.5,
        pad=12,
    )
    ax.set_ylabel("Saved USD", color="#cbd5e1", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(names, color="#f1f5f9", fontsize=10)
    ax.legend(facecolor="#1e293b", edgecolor="#475569", labelcolor="#f1f5f9", fontsize=9)
    fig.tight_layout()
    fig.savefig(output_dir / "cost_savings.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


async def run_all_baselines(cfg: BenchmarkConfig) -> dict[str, Any]:
    records = load_dataset(cfg.dataset_path, cfg.seed, cfg.limit)
    positive_pairs = sum(1 for r in records if r["expected_intent_match"])
    negative_pairs = len(records) - positive_pairs

    started_proc = await ensure_mock_llm_running(cfg.mock_llm_url)
    try:
        async with httpx.AsyncClient(
            base_url=cfg.mock_llm_url.rstrip("/"),
            timeout=httpx.Timeout(60.0, connect=5.0),
        ) as client:
            no_cache_metrics, no_cache_query_costs, _ = await _run_no_cache_baseline(
                client, records, cfg
            )

            naive_metrics = await _run_semantic_baseline(
                client,
                records,
                cfg,
                baseline_key="naive_cosine",
                baseline_name="Naive Cosine Cache",
                description=(
                    f"SemanticVectorIndex (cosine threshold={cfg.threshold}, "
                    "offline BLAKE2b encoder) with NO intent verification."
                ),
                intent_verifier=_BypassIntentVerifier(),
                no_cache_query_costs_usd=no_cache_query_costs,
            )

            tokenshield_metrics = await _run_semantic_baseline(
                client,
                records,
                cfg,
                baseline_key="tokenshield",
                baseline_name="TokenShield",
                description=(
                    f"SemanticVectorIndex (cosine threshold={cfg.threshold}, "
                    "offline BLAKE2b encoder) gated by real IntentVerifier.verify()."
                ),
                intent_verifier=_get_backend().intent_verifier_cls(),
                no_cache_query_costs_usd=no_cache_query_costs,
            )
    finally:
        if started_proc is not None and started_proc.returncode is None:
            started_proc.terminate()
            try:
                await asyncio.wait_for(started_proc.wait(), timeout=5.0)
            except TimeoutError:
                started_proc.kill()
                await started_proc.wait()

    baselines = [no_cache_metrics, naive_metrics, tokenshield_metrics]
    payload: dict[str, Any] = {
        "config": {
            "dataset_path": str(cfg.dataset_path),
            "dataset_sha256": cfg.dataset_sha256,
            "total_pairs": len(records),
            "positive_pairs": positive_pairs,
            "negative_pairs": negative_pairs,
            "seed": cfg.seed,
            "limit": cfg.limit,
            "model": cfg.model,
            "threshold": cfg.threshold,
            "mock_latency_ms": cfg.mock_latency_ms,
            "mock_llm_url": cfg.mock_llm_url,
            "concurrency": cfg.concurrency,
            "embedding_mode": cfg.embedding_mode,
        },
        "baselines": baselines,
    }

    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    (cfg.output_dir / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    write_csv(cfg.output_dir / "results.csv", baselines)
    write_markdown(cfg.output_dir / "results.md", payload)
    generate_charts(cfg.output_dir, baselines)

    return payload


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run reproducible 3-baseline TokenShield cache benchmark."
    )
    parser.add_argument(
        "--dataset",
        default=str(DEFAULT_DATASET_PATH),
        help="Path to labeled benchmark JSONL dataset.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Directory to write results.json, results.csv, results.md, and PNG charts.",
    )
    parser.add_argument(
        "--mock-llm-url",
        default=DEFAULT_MOCK_LLM_URL,
        help="Base URL for the mock LLM server.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Model name sent to mock LLM and estimate_cost_usd().",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help="Cosine similarity threshold for semantic cache baselines.",
    )
    parser.add_argument(
        "--mock-latency-ms",
        type=int,
        default=DEFAULT_MOCK_LATENCY_MS,
        help="Fixed X-Mock-Latency-Ms header sent to the mock LLM server.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Random seed controlling deterministic dataset ordering.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Use only the first N pairs (after seeded ordering) for quick tests.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_CONCURRENCY,
        help="Maximum concurrent upstream HTTP calls to mock LLM.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    os.environ.setdefault("PYTHONHASHSEED", "0")
    args = parse_args(argv)
    dataset_path = Path(args.dataset).resolve()
    output_dir = Path(args.output_dir).resolve()

    cfg = BenchmarkConfig(
        dataset_path=dataset_path,
        dataset_sha256=_sha256_file(dataset_path),
        output_dir=output_dir,
        mock_llm_url=args.mock_llm_url,
        model=args.model,
        threshold=args.threshold,
        mock_latency_ms=args.mock_latency_ms,
        seed=args.seed,
        limit=args.limit,
        concurrency=args.concurrency,
    )

    payload = asyncio.run(run_all_baselines(cfg))

    print("\n=== TokenShield 3-Baseline Benchmark Summary ===")
    print(f"Pairs: {payload['config']['total_pairs']} | Seed: {cfg.seed} | Threshold: {cfg.threshold}")
    print(f"Dataset SHA-256: {cfg.dataset_sha256[:16]}... | Mock latency: {cfg.mock_latency_ms} ms")
    print()
    for line in _format_summary_lines(payload["baselines"]):
        print(line)
    print(f"\nOutputs saved to: {output_dir}")


if __name__ == "__main__":
    main()
