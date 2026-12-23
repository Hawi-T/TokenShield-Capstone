# TokenShield 3-Baseline Benchmark Results

## Reproducibility Config

- **Dataset:** `/home/hawi/TokenShield-Capstone/benchmarks/dataset.jsonl` (1000 pairs: 500 positive, 500 negative)
- **Dataset SHA-256:** `867003c7140444c5e364669b5c4933ef2af53bb1969da67f58adb79a32b703dc`
- **Seed:** `42` (limit: `None`)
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
| No Cache | 0.00% | 0.00% | 0.00% | 278.07 | 374.57 | $0.016730 | $0.000000 | 0.00% | Baseline |
| Naive Cosine Cache | 66.60% | 50.00% | 83.20% | 0.50 | 367.34 | $0.005547 | $0.011183 | 66.84% | WRONG ANSWERS: 416 FP hits ($0.006417 saved on wrong answers) |
| TokenShield | 25.00% | 50.00% | 0.00% | 253.39 | 368.39 | $0.011965 | $0.004765 | 28.48% | NFR-02 PASS (<2% FPR) |

> **Note on cost savings & wrong answers:** False-positive cache hits still avoid an upstream call, so they count toward raw cost savings — but they return the **wrong answer**. Naive Cosine's high savings come primarily from unsafe false positives.

## Recall Note

Config: encoder=`offline`, threshold=`0.88`, PII redaction=`on`.

- **Naive Cosine Cache:** `paraphrase` TPR = 0/250 (0.00%); `pii_guard` TPR = 100/100 (100.00%).
- **TokenShield:** `paraphrase` TPR = 0/250 (0.00%); `pii_guard` TPR = 100/100 (100.00%).

The offline BLAKE2b word/character n-gram encoder gives lexically different paraphrases lower similarity despite their shared intent, so they miss at the selected threshold; the threshold sweep shows Naive Cosine Cache paraphrase TPR changes from 0.00% at 0.88 to 71.60% at 0.70; TokenShield paraphrase TPR changes from 0.00% at 0.88 to 71.60% at 0.70; TokenShield FPR stayed at 0.00% across thresholds.

## Paraphrase Score Diagnostic

Using the selected `offline` encoder, cosine similarity for 250 paraphrase prompt/pair_prompt pairs ranged from 0.576149 (min), 0.719936 (median), to 0.865249 (max).

## Answer Verification (Provenance-Based Evidence)

| Baseline | Verified Correct Hits | Verified Correct Rate | Confirmed Wrong Hits | Confirmed Wrong Rate | Label FP | Cross-Pair Hits | Unknown Source Hits | Exact-Repeat Answer Match |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No Cache | 0 | n/a | 0 | n/a | 0 | 0 | 0 | n/a |
| Naive Cosine Cache | 250 | 50.00% | 416 | 83.20% | 416 | 14 | 0 | 100.00% |
| TokenShield | 250 | 50.00% | 0 | 0.00% | 0 | 0 | 0 | 100.00% |

Label-based FPR counts any cache hit on a pair labeled `expected_intent_match=false`. Answer-verified metrics inspect the actual `choices[0].message.content` returned by the cache: `verified_correct_hits` require a label-true pair whose cached answer came from its own partner prompt (`own_partner`), while `confirmed_wrong_hits` require a label-false pair whose cached answer differs from the fresh No Cache reference answer for `pair_prompt` (proving the user received an answer written for a different prompt). `cross_pair_hits` are reported separately and indicate the shared cache served a stored answer belonging to a different pair's prompt rather than the query's own partner.

## Per-Category Breakdown

| Baseline | Category | Expected Match | Hits / Total | TP | FP | FN | TN | Verified Correct | Confirmed Wrong | Cross-Pair | p50 (ms) | p95 (ms) | Saved (USD) |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No Cache | `entity_swap` | No | 0/200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 279.65 | 379.61 | $0.000000 |
| No Cache | `exact_repeat` | Yes | 0/150 | 0 | 0 | 150 | 0 | 0 | 0 | 0 | 276.38 | 367.67 | $0.000000 |
| No Cache | `negated_intent` | No | 0/200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 277.06 | 378.07 | $0.000000 |
| No Cache | `numeric_diff` | No | 0/100 | 0 | 0 | 0 | 100 | 0 | 0 | 0 | 280.27 | 366.13 | $0.000000 |
| No Cache | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 0 | 0 | 0 | 276.81 | 367.43 | $0.000000 |
| No Cache | `pii_guard` | Yes | 0/100 | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 276.86 | 373.05 | $0.000000 |
| Naive Cosine Cache | `entity_swap` | No | 176/200 | 0 | 176 | 0 | 24 | 0 | 176 | 0 | 0.38 | 303.41 | $0.002292 |
| Naive Cosine Cache | `exact_repeat` | Yes | 150/150 | 150 | 0 | 0 | 0 | 150 | 0 | 0 | 0.49 | 0.66 | $0.002838 |
| Naive Cosine Cache | `negated_intent` | No | 140/200 | 0 | 140 | 0 | 60 | 0 | 140 | 0 | 0.48 | 376.48 | $0.002504 |
| Naive Cosine Cache | `numeric_diff` | No | 100/100 | 0 | 100 | 0 | 0 | 0 | 100 | 14 | 0.43 | 0.55 | $0.001621 |
| Naive Cosine Cache | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 0 | 0 | 0 | 290.77 | 392.29 | $0.000000 |
| Naive Cosine Cache | `pii_guard` | Yes | 100/100 | 100 | 0 | 0 | 0 | 100 | 0 | 0 | 0.50 | 0.61 | $0.001928 |
| TokenShield | `entity_swap` | No | 0/200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 275.78 | 379.91 | $0.000000 |
| TokenShield | `exact_repeat` | Yes | 150/150 | 150 | 0 | 0 | 0 | 150 | 0 | 0 | 0.54 | 0.79 | $0.002838 |
| TokenShield | `negated_intent` | No | 0/200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 282.52 | 402.42 | $0.000000 |
| TokenShield | `numeric_diff` | No | 0/100 | 0 | 0 | 0 | 100 | 0 | 0 | 0 | 281.73 | 366.11 | $0.000000 |
| TokenShield | `paraphrase` | Yes | 0/250 | 0 | 0 | 250 | 0 | 0 | 0 | 0 | 279.69 | 368.30 | $0.000000 |
| TokenShield | `pii_guard` | Yes | 100/100 | 100 | 0 | 0 | 0 | 100 | 0 | 0 | 0.54 | 0.78 | $0.001928 |

## Generated Artifacts

- `results.json` — full configuration, summary metrics, and per-category breakdown
- `results.csv` — one row per baseline
- `results.md` — this report
- `latency_comparison.png` — p50 / p95 query latency by baseline
- `hit_rate_vs_fpr.png` — cache hit rate vs. false-positive rate (with 2% NFR-02 limit)
- `cost_savings.png` — valid vs. false-positive cost savings (USD and %) by baseline
- `answer_verification.png` — verified correct vs. confirmed wrong vs. cross-pair hits
- `threshold_sweep.csv` — hit rate, TPR and FPR per threshold for Naive Cosine and TokenShield
- `threshold_sweep.png` — hit rate and false-positive rate versus threshold

## Limitations

- Encoder used: `offline`; the offline encoder measures word overlap, not meaning.
- Labels come from the dataset generator or hand-writing, not judgment by a real LLM.
- Latency uses the fixed mock delay of 200 ms, not real provider speed.
- The benchmark calls the Tier-2 cache and verifier directly, not the full gateway pipeline.
