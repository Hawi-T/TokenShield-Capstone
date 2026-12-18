"""Unit & NFR-02 benchmark tests for IntentVerifier (FR-CACHE-03, NFR-02)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.cache.intent_verifier import IntentVerifier
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext

REPO_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = REPO_ROOT / "benchmarks" / "dataset.jsonl"


def _ctx(prompt: str) -> GatewayContext:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=(ChatMessage(role="user", content=prompt),),
        temperature=0.0,
    )
    return GatewayContext.from_request(req)


async def test_intent_verifier_accepts_exact_and_paraphrase_matches() -> None:
    verifier = IntentVerifier()

    ok_exact, score_exact = await verifier.verify(
        _ctx("Explain what a token bucket rate limiter does."),
        "user: Explain what a token bucket rate limiter does.",
        0.99,
    )
    assert ok_exact is True
    assert score_exact >= 0.99

    ok_para, score_para = await verifier.verify(
        _ctx("How do I reverse a linked list in Python?"),
        "Show me a Python function to reverse a singly linked list.",
        0.91,
    )
    assert ok_para is True
    assert score_para >= 0.85


@pytest.mark.parametrize(
    "query,candidate",
    [
        (
            "Write a SQL query to delete inactive users.",
            "Write a SQL query that does NOT delete inactive users, only selects them.",
        ),
        ("Enable semantic caching in Redis.", "Disable semantic caching in Redis."),
        ("What is the capital of France?", "What is the capital of Germany?"),
        (
            "Configure rate limit to 50 requests per second.",
            "Configure rate limit to 100 requests per second.",
        ),
        ("Sort a list in Python.", "Sort a list in Rust."),
        ("How do I inspect `rate_limiter.py`?", "How do I inspect `circuit_breaker.py`?"),
        ("Who created FastAPI?", "When was FastAPI created?"),
    ],
)
async def test_intent_verifier_rejects_false_positive_candidates(
    query: str,
    candidate: str,
) -> None:
    verifier = IntentVerifier()
    ok, _score = await verifier.verify(_ctx(query), candidate, 0.95)
    assert ok is False


async def test_intent_verifier_handles_empty_and_pii_prompts() -> None:
    verifier = IntentVerifier()
    assert (await verifier.verify(_ctx("hello"), "", 0.9))[0] is False

    ok_pii, _ = await verifier.verify(
        _ctx("Summarize ticket for alice.smith@example.com with SSN 123-45-6789."),
        "Summarize ticket for bob.jones@example.com with SSN 987-65-4321.",
        0.94,
    )
    assert ok_pii is True


async def test_1000_prompt_benchmark_false_positive_rate_under_2_percent() -> None:
    """NFR-02: Evaluate IntentVerifier across all 1,000 labeled pairs in benchmarks/dataset.jsonl."""
    assert DATASET_PATH.exists()
    records = [
        json.loads(line)
        for line in DATASET_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(records) == 1000

    categories = {r["category"] for r in records}
    assert {
        "exact_repeat",
        "paraphrase",
        "negated_intent",
        "entity_swap",
        "numeric_diff",
        "pii_guard",
    }.issubset(categories)

    verifier = IntentVerifier()
    negatives = 0
    false_positives = 0
    positives = 0
    true_positives = 0

    for item in records:
        ok, _ = await verifier.verify(_ctx(item["prompt"]), item["pair_prompt"], 0.93)
        if item["expected_intent_match"]:
            positives += 1
            if ok:
                true_positives += 1
        else:
            negatives += 1
            if ok:
                false_positives += 1

    fpr = false_positives / negatives
    tpr = true_positives / positives
    assert fpr < 0.02, f"False-positive rate {fpr:.4%} exceeds 2.0% NFR-02 ceiling"
    assert tpr >= 0.95, f"True-positive rate {tpr:.4%} unexpectedly low"
