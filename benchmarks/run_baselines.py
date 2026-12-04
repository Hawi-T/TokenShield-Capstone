"""Baseline latency & cache-precision benchmark runner for TokenShield."""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path
from typing import Any

import httpx


def load_dataset(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records


async def run_benchmark(gateway_url: str, dataset_path: Path) -> dict[str, Any]:
    records = load_dataset(dataset_path)
    latencies_ms: list[float] = []
    cache_hits = 0
    false_positives = 0
    negated_total = 0

    async with httpx.AsyncClient(base_url=gateway_url, timeout=30.0) as client:
        for item in records:
            for idx, prompt_key in enumerate(("prompt", "pair_prompt")):
                payload = {
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": item[prompt_key]}],
                    "temperature": 0.0,
                }
                start = time.perf_counter()
                resp = await client.post("/v1/chat/completions", json=payload)
                resp.raise_for_status()
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                latencies_ms.append(elapsed_ms)

                meta = resp.json().get("tokenshield_meta", {})
                if idx == 1:
                    is_hit = bool(meta.get("cache_hit", False))
                    if is_hit:
                        cache_hits += 1
                    if not item["expected_intent_match"]:
                        negated_total += 1
                        if is_hit:
                            false_positives += 1

    sorted_lat = sorted(latencies_ms)
    p95_idx = max(0, int(0.95 * len(sorted_lat)) - 1) if sorted_lat else 0
    return {
        "samples": len(records),
        "total_requests": len(latencies_ms),
        "p50_latency_ms": round(statistics.median(sorted_lat), 2) if sorted_lat else 0.0,
        "p95_latency_ms": round(sorted_lat[p95_idx], 2) if sorted_lat else 0.0,
        "pair_cache_hits": cache_hits,
        "false_positive_rate": round(false_positives / negated_total, 4) if negated_total else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TokenShield baseline benchmark.")
    parser.add_argument("--gateway-url", default="http://localhost:8000")
    parser.add_argument("--dataset", default=str(Path(__file__).with_name("dataset.jsonl")))
    args = parser.parse_args()

    summary = asyncio.run(run_benchmark(args.gateway_url, Path(args.dataset)))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
