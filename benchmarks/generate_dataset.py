"""Deterministic generator for the 1,000-pair TokenShield benchmark dataset (Issue #5)."""

from __future__ import annotations

import json
from pathlib import Path

TOPICS = [
    ("token bucket rate limiting", "Redis Lua scripting"),
    ("HNSW vector indexing", "cosine similarity search"),
    ("circuit breaker state machines", "upstream failover"),
    ("salted SHA-256 hashing", "constant-time verification"),
    ("PII redaction pipelines", "regex entity masking"),
    ("prompt injection guardrails", "delimiter sanitization"),
    ("BCNF database normalization", "PostgreSQL indexing"),
    ("asynchronous FastAPI endpoints", "connection pooling"),
    ("Alembic schema migrations", "transactional DDL"),
    ("semantic loop detection", "sliding window deduplication"),
    ("Docker healthchecks", "container orchestration"),
    ("Next.js server components", "Tailwind CSS layouts"),
    ("HTTP 429 retry-after headers", "exponential backoff"),
    ("Z-score spend anomaly alerts", "monthly budget enforcement"),
    ("JWT token validation", "key rotation"),
    ("asyncpg batch telemetry", "background task queues"),
    ("TLS certificate pinning", "mutual authentication"),
    ("GraphQL query batching", "N+1 query prevention"),
    ("load balancer health probes", "graceful shutdown"),
    ("structured JSON logging", "request correlation IDs"),
]

LANGUAGES = ["Python", "Rust", "Go", "TypeScript", "Java", "C#", "Kotlin", "Swift"]
DATABASES = ["PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Cassandra"]
COUNTRIES = [
    ("France", "Paris"),
    ("Germany", "Berlin"),
    ("Japan", "Tokyo"),
    ("Ethiopia", "Addis Ababa"),
    ("Canada", "Ottawa"),
    ("Brazil", "Brasilia"),
    ("India", "New Delhi"),
    ("Kenya", "Nairobi"),
    ("Spain", "Madrid"),
    ("Italy", "Rome"),
]
CLOUDS = ["AWS", "GCP", "Azure", "Cloudflare"]

ACTION_OPPOSITES = [
    ("enable", "disable", "Enable", "Disable"),
    ("allow", "block", "Allow", "Block"),
    ("create", "delete", "Create", "Delete"),
    ("include", "exclude", "Include", "Exclude"),
    ("encrypt", "decrypt", "Encrypt", "Decrypt"),
    ("start", "stop", "Start", "Stop"),
    ("grant", "revoke", "Grant", "Revoke"),
    ("read", "write", "Read", "Write"),
    ("compress", "decompress", "Compress", "Decompress"),
    ("asc", "desc", "ascending", "descending"),
]


def build_records() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    idx = 1

    def add(category: str, prompt: str, pair_prompt: str, expected: bool) -> None:
        nonlocal idx
        records.append(
            {
                "id": f"bench-{idx:04d}",
                "category": category,
                "prompt": prompt,
                "expected_intent_match": expected,
                "pair_prompt": pair_prompt,
            }
        )
        idx += 1

    # 1. Exact repeats (150 pairs, expected=True)
    for i in range(150):
        topic, sub = TOPICS[i % len(TOPICS)]
        lang = LANGUAGES[i % len(LANGUAGES)]
        p = f"Explain how {topic} works with {sub} in {lang} (variant {i + 1})."
        add("exact_repeat", p, p, True)

    # 2. Paraphrases (250 pairs, expected=True)
    paraphrase_templates = [
        (
            "How do I implement {topic} in {lang}?",
            "Show me a {lang} example to implement {topic}.",
        ),
        (
            "Explain {topic} and {sub} briefly.",
            "Describe {topic} and {sub} in short.",
        ),
        (
            "How can I build {topic} using {db}?",
            "Provide a guide to create {topic} with {db}.",
        ),
        (
            "Summarize the benefits of {topic} for {sub}.",
            "Give a quick recap of {topic} benefits for {sub}.",
        ),
        (
            "How do I verify {topic} errors in {lang}?",
            "Show how to validate {topic} failures in {lang}.",
        ),
    ]
    for i in range(250):
        topic, sub = TOPICS[i % len(TOPICS)]
        lang = LANGUAGES[(i // len(TOPICS)) % len(LANGUAGES)]
        db = DATABASES[(i // 3) % len(DATABASES)]
        t1, t2 = paraphrase_templates[i % len(paraphrase_templates)]
        # Append unique numeric tag matching on both sides so all 250 pairs are distinct
        p1 = t1.format(topic=topic, sub=sub, lang=lang, db=db) + f" [case {i + 1}]"
        p2 = t2.format(topic=topic, sub=sub, lang=lang, db=db) + f" [case {i + 1}]"
        add("paraphrase", p1, p2, True)

    # 3. Negated intents & polarity inversions (200 pairs, expected=False)
    for i in range(200):
        topic, _ = TOPICS[i % len(TOPICS)]
        db = DATABASES[i % len(DATABASES)]
        if i % 2 == 0:
            p1 = f"Write a {db} rule to enforce {topic} for request {i + 1}."
            p2 = f"Write a {db} rule that does NOT enforce {topic} for request {i + 1}."
        else:
            pos, neg, cap_pos, cap_neg = ACTION_OPPOSITES[i % len(ACTION_OPPOSITES)]
            p1 = f"{cap_pos} {topic} in {db} configuration #{i + 1} ({pos})."
            p2 = f"{cap_neg} {topic} in {db} configuration #{i + 1} ({neg})."
        add("negated_intent", p1, p2, False)

    # 4. Entity swaps (200 pairs, expected=False)
    for i in range(200):
        mode = i % 4
        if mode == 0:
            c1 = COUNTRIES[i % len(COUNTRIES)][0]
            c2 = COUNTRIES[(i + 1) % len(COUNTRIES)][0]
            add(
                "entity_swap",
                f"What is the capital city of {c1}? (ref {i + 1})",
                f"What is the capital city of {c2}? (ref {i + 1})",
                False,
            )
        elif mode == 1:
            l1 = LANGUAGES[i % len(LANGUAGES)]
            l2 = LANGUAGES[(i + 1) % len(LANGUAGES)]
            topic, _ = TOPICS[i % len(TOPICS)]
            add(
                "entity_swap",
                f"Implement {topic} in {l1} (sample {i + 1}).",
                f"Implement {topic} in {l2} (sample {i + 1}).",
                False,
            )
        elif mode == 2:
            d1 = DATABASES[i % len(DATABASES)]
            d2 = DATABASES[(i + 1) % len(DATABASES)]
            add(
                "entity_swap",
                f"How do I tune indexes in {d1} for workload {i + 1}?",
                f"How do I tune indexes in {d2} for workload {i + 1}?",
                False,
            )
        else:
            cl1 = CLOUDS[i % len(CLOUDS)]
            cl2 = CLOUDS[(i + 1) % len(CLOUDS)]
            add(
                "entity_swap",
                f"Deploy gateway container on {cl1} cluster {i + 1}.",
                f"Deploy gateway container on {cl2} cluster {i + 1}.",
                False,
            )

    # 5. Numeric / version / parameter differences (100 pairs, expected=False)
    for i in range(100):
        topic, _ = TOPICS[i % len(TOPICS)]
        v1 = 10 + i
        v2 = 11 + i
        add(
            "numeric_diff",
            f"Configure {topic} with rate limit {v1} requests per second.",
            f"Configure {topic} with rate limit {v2} requests per second.",
            False,
        )

    # 6. PII-redacted equivalent prompts (100 pairs, expected=True)
    for i in range(100):
        topic, _ = TOPICS[i % len(TOPICS)]
        e1 = f"user{i}@alpha.example.com"
        e2 = f"client{i}@beta.example.org"
        s1 = f"{100 + (i % 800):03d}-{10 + (i % 89):02d}-{1000 + i:04d}"
        s2 = f"{200 + (i % 700):03d}-{20 + (i % 79):02d}-{2000 + i:04d}"
        add(
            "pii_guard",
            f"Summarize support ticket #{i + 1} on {topic} for {e1} with SSN {s1}.",
            f"Summarize support ticket #{i + 1} on {topic} for {e2} with SSN {s2}.",
            True,
        )

    assert len(records) == 1000, f"Expected 1000 records, got {len(records)}"
    return records


def main() -> None:
    out_path = Path(__file__).with_name("dataset.jsonl")
    records = build_records()
    with out_path.open("w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec) + "\n")
    print(f"Wrote {len(records)} benchmark pairs to {out_path}")


if __name__ == "__main__":
    main()
