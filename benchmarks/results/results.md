# TokenShield 3-Baseline Benchmark Results

## Reproducibility Config

- **Dataset:** `/home/hawi/TokenShield-Capstone/benchmarks/dataset.jsonl` (1000 pairs: 500 positive, 500 negative)
- **Dataset SHA-256:** `867003c7140444c5e364669b5c4933ef2af53bb1969da67f58adb79a32b703dc`
- **Seed:** `42` (limit: `None`)
- **Model:** `gpt-4o-mini`
- **Similarity threshold:** `0.88`
- **Embedding mode:** `blake2b_ngram_offline (use_sentence_transformer=False)`
- **Mock LLM URL / Latency:** `http://localhost:8001` / `200 ms`
- **Concurrency (upstream HTTP):** `25`

## Summary Comparison (Query Phase)

| Baseline | Hit Rate | TPR (Pos) | FPR (Neg) | p50 (ms) | p95 (ms) | Query Cost | Savings (USD) | Savings (%) | Notes |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| No Cache | 0.00% | 0.00% | 0.00% | 324.49 | 385.63 | $0.016730 | $0.000000 | 0.00% | Baseline |
| Naive Cosine Cache | 56.60% | 30.00% | 83.20% | 0.45 | 359.22 | $0.007475 | $0.009255 | 55.32% | WRONG ANSWERS: 416 FP hits ($0.006417 saved on wrong answers) |
| TokenShield | 15.00% | 30.00% | 0.00% | 300.04 | 364.78 | $0.013892 | $0.002838 | 16.96% | NFR-02 PASS (<2% FPR) |

> **Note on cost savings & wrong answers:** False-positive cache hits still avoid an upstream call, so they count toward raw cost savings — but they return the **wrong answer**. Naive Cosine's high savings come primarily from unsafe false positives.

> **Note on encoder recall:** Both semantic baselines use the default offline BLAKE2b word/trigram encoder (`use_sentence_transformer=False`). Exact repeats clear `0.88` cosine similarity, whereas heavily paraphrased prompts and unredacted PII pairs fall below `0.88` without a dense transformer encoder and Stage-1 PII redaction.

## Per-Category Breakdown

| Baseline | Category | Expected Match | Hits / Total | TP | FP | FN | TN | p50 (ms) | p95 (ms) | Saved (USD) |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No Cache | `entity_swap` | No | 0/200 | 0 | 0 | 0 | 200 | 322.52 | 394.88 | $0.000000 |
| No Cache | `exact_repeat` | Yes | 0/150 | 0 | 0 | 150 | 0 | 321.82 | 364.01 | $0.000000 |
| No Cache | `negated_intent` | No | 0/200 | 0 | 0 | 0 | 200 | 327.94 | 410.76 | $0.000000 |
| No Cache | `numeric_diff` | No | 0/100 | 0 | 0 | 0 | 100 | 325.06 | 375.40 | $0.000000 |
| No Cache | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 323.44 | 386.46 | $0.000000 |
| No Cache | `pii_guard` | Yes | 0/100 | 0 | 0 | 100 | 0 | 327.23 | 376.54 | $0.000000 |
| Naive Cosine Cache | `entity_swap` | No | 176/200 | 0 | 176 | 0 | 24 | 0.34 | 317.99 | $0.002292 |
| Naive Cosine Cache | `exact_repeat` | Yes | 150/150 | 150 | 0 | 0 | 0 | 0.43 | 0.61 | $0.002838 |
| Naive Cosine Cache | `negated_intent` | No | 140/200 | 0 | 140 | 0 | 60 | 0.42 | 346.14 | $0.002504 |
| Naive Cosine Cache | `numeric_diff` | No | 100/100 | 0 | 100 | 0 | 0 | 0.39 | 0.42 | $0.001621 |
| Naive Cosine Cache | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 302.00 | 376.83 | $0.000000 |
| Naive Cosine Cache | `pii_guard` | Yes | 0/100 | 0 | 0 | 100 | 0 | 286.10 | 371.60 | $0.000000 |
| TokenShield | `entity_swap` | No | 0/200 | 0 | 0 | 0 | 200 | 318.60 | 372.30 | $0.000000 |
| TokenShield | `exact_repeat` | Yes | 150/150 | 150 | 0 | 0 | 0 | 0.47 | 0.59 | $0.002838 |
| TokenShield | `negated_intent` | No | 0/200 | 0 | 0 | 0 | 200 | 310.31 | 364.21 | $0.000000 |
| TokenShield | `numeric_diff` | No | 0/100 | 0 | 0 | 0 | 100 | 322.07 | 367.24 | $0.000000 |
| TokenShield | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 307.32 | 369.62 | $0.000000 |
| TokenShield | `pii_guard` | Yes | 0/100 | 0 | 0 | 100 | 0 | 305.71 | 366.06 | $0.000000 |

## Generated Artifacts

- `results.json` — full configuration, summary metrics, and per-category breakdown
- `results.csv` — one row per baseline
- `results.md` — this report
- `latency_comparison.png` — p50 / p95 query latency by baseline
- `hit_rate_vs_fpr.png` — cache hit rate vs. false-positive rate (with 2% NFR-02 limit)
- `cost_savings.png` — valid vs. false-positive cost savings (USD and %) by baseline
