# TokenShield 3-Baseline Benchmark Results

## Reproducibility Config

- **Dataset:** `/home/hawi/TokenShield-Capstone/benchmarks/dataset.jsonl` (300 pairs: 145 positive, 155 negative)
- **Dataset SHA-256:** `867003c7140444c5e364669b5c4933ef2af53bb1969da67f58adb79a32b703dc`
- **Seed:** `42` (limit: `300`)
- **Model:** `gpt-4o-mini`
- **Similarity threshold:** `0.88`
- **Encoder requested / used:** `offline` / `offline`
- **Embedding mode:** `blake2b_ngram_offline (use_sentence_transformer=False)`
- **PII redaction (semantic baselines):** `on`
- **Mock LLM URL / Latency:** `http://localhost:8001` / `200 ms`
- **Concurrency (upstream HTTP):** `25`

## Summary Comparison (Query Phase)

| Baseline | Hit Rate | TPR (Pos) | FPR (Neg) | p50 (ms) | p95 (ms) | Query Cost | Savings (USD) | Savings (%) | Notes |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| No Cache | 0.00% | 0.00% | 0.00% | 300.79 | 345.57 | $0.004967 | $0.000000 | 0.00% | Baseline |
| Naive Cosine Cache | 62.33% | 46.21% | 77.42% | 0.87 | 321.47 | $0.001840 | $0.003127 | 62.96% | WRONG ANSWERS: 120 FP hits ($0.001850 saved on wrong answers) |
| TokenShield | 22.33% | 46.21% | 0.00% | 296.57 | 352.06 | $0.003690 | $0.001277 | 25.70% | NFR-02 PASS (<2% FPR) |

> **Note on cost savings & wrong answers:** False-positive cache hits still avoid an upstream call, so they count toward raw cost savings — but they return the **wrong answer**. Naive Cosine's high savings come primarily from unsafe false positives.

## Recall Note

Config: encoder=`offline`, threshold=`0.88`, PII redaction=`on`.

- **Naive Cosine Cache:** `paraphrase` TPR = 0/78 (0.00%); `pii_guard` TPR = 28/28 (100.00%).
- **TokenShield:** `paraphrase` TPR = 0/78 (0.00%); `pii_guard` TPR = 28/28 (100.00%).

The offline BLAKE2b word/character n-gram encoder gives lexically different paraphrases lower similarity despite their shared intent, so they miss at the selected threshold; the threshold sweep shows Naive Cosine Cache paraphrase TPR changes from 0.00% at 0.88 to 66.67% at 0.70; TokenShield paraphrase TPR changes from 0.00% at 0.88 to 66.67% at 0.70.

## Paraphrase Score Diagnostic

Using the selected `offline` encoder, cosine similarity for 78 paraphrase prompt/pair_prompt pairs ranged from 0.576149 (min), 0.710187 (median), to 0.863314 (max).

## Answer Verification (Provenance-Based Evidence)

| Baseline | Verified Correct Hits | Verified Correct Rate | Confirmed Wrong Hits | Confirmed Wrong Rate | Label FP | Cross-Pair Hits | Unknown Source Hits | Exact-Repeat Answer Match |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No Cache | 0 | n/a | 0 | n/a | 0 | 0 | 0 | n/a |
| Naive Cosine Cache | 67 | 46.21% | 120 | 77.42% | 120 | 2 | 0 | 100.00% |
| TokenShield | 67 | 46.21% | 0 | 0.00% | 0 | 0 | 0 | 100.00% |

Label-based FPR counts any cache hit on a pair labeled `expected_intent_match=false`. Answer-verified metrics inspect the actual `choices[0].message.content` returned by the cache: `verified_correct_hits` require a label-true pair whose cached answer came from its own partner prompt (`own_partner`), while `confirmed_wrong_hits` require a label-false pair whose cached answer differs from the fresh No Cache reference answer for `pair_prompt` (proving the user received an answer written for a different prompt). `cross_pair_hits` are reported separately and indicate the shared cache served a stored answer belonging to a different pair's prompt rather than the query's own partner.

## Per-Category Breakdown

| Baseline | Category | Expected Match | Hits / Total | TP | FP | FN | TN | Verified Correct | Confirmed Wrong | Cross-Pair | p50 (ms) | p95 (ms) | Saved (USD) |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No Cache | `entity_swap` | No | 0/62 | 0 | 0 | 0 | 62 | 0 | 0 | 0 | 298.07 | 342.03 | $0.000000 |
| No Cache | `exact_repeat` | Yes | 0/39 | 0 | 0 | 39 | 0 | 0 | 0 | 0 | 302.96 | 369.00 | $0.000000 |
| No Cache | `negated_intent` | No | 0/68 | 0 | 0 | 0 | 68 | 0 | 0 | 0 | 306.20 | 343.28 | $0.000000 |
| No Cache | `numeric_diff` | No | 0/25 | 0 | 0 | 0 | 25 | 0 | 0 | 0 | 285.49 | 359.08 | $0.000000 |
| No Cache | `paraphrase` | Yes | 0/78 | 0 | 0 | 78 | 0 | 0 | 0 | 0 | 300.33 | 337.16 | $0.000000 |
| No Cache | `pii_guard` | Yes | 0/28 | 0 | 0 | 28 | 0 | 0 | 0 | 0 | 303.05 | 331.01 | $0.000000 |
| Naive Cosine Cache | `entity_swap` | No | 51/62 | 0 | 51 | 0 | 11 | 0 | 51 | 0 | 0.62 | 305.67 | $0.000668 |
| Naive Cosine Cache | `exact_repeat` | Yes | 39/39 | 39 | 0 | 0 | 0 | 39 | 0 | 0 | 0.41 | 1.58 | $0.000739 |
| Naive Cosine Cache | `negated_intent` | No | 44/68 | 0 | 44 | 0 | 24 | 0 | 44 | 0 | 0.84 | 282.10 | $0.000778 |
| Naive Cosine Cache | `numeric_diff` | No | 25/25 | 0 | 25 | 0 | 0 | 0 | 25 | 2 | 0.39 | 1.30 | $0.000404 |
| Naive Cosine Cache | `paraphrase` | Yes | 0/78 | 0 | 0 | 78 | 0 | 0 | 0 | 0 | 266.40 | 341.28 | $0.000000 |
| Naive Cosine Cache | `pii_guard` | Yes | 28/28 | 28 | 0 | 0 | 0 | 28 | 0 | 0 | 0.45 | 1.27 | $0.000538 |
| TokenShield | `entity_swap` | No | 0/62 | 0 | 0 | 0 | 62 | 0 | 0 | 0 | 300.40 | 348.90 | $0.000000 |
| TokenShield | `exact_repeat` | Yes | 39/39 | 39 | 0 | 0 | 0 | 39 | 0 | 0 | 0.44 | 1.20 | $0.000739 |
| TokenShield | `negated_intent` | No | 0/68 | 0 | 0 | 0 | 68 | 0 | 0 | 0 | 314.41 | 350.86 | $0.000000 |
| TokenShield | `numeric_diff` | No | 0/25 | 0 | 0 | 0 | 25 | 0 | 0 | 0 | 318.42 | 356.95 | $0.000000 |
| TokenShield | `paraphrase` | Yes | 0/78 | 0 | 0 | 78 | 0 | 0 | 0 | 0 | 320.53 | 354.62 | $0.000000 |
| TokenShield | `pii_guard` | Yes | 28/28 | 28 | 0 | 0 | 0 | 28 | 0 | 0 | 0.45 | 1.15 | $0.000538 |

## Generated Artifacts

- `results.json` — full configuration, summary metrics, and per-category breakdown
- `results.csv` — one row per baseline
- `results.md` — this report
- `latency_comparison.png` — p50 / p95 query latency by baseline
- `hit_rate_vs_fpr.png` — cache hit rate vs. false-positive rate (with 2% NFR-02 limit)
- `cost_savings.png` — valid vs. false-positive cost savings (USD and %) by baseline
- `answer_verification.png` — verified correct vs. confirmed wrong vs. cross-pair hits
- `threshold_sweep.csv` / `threshold_sweep.png` — hit rate, true-positive rate, and false-positive rate by threshold
