# Fact Brain Evaluation Results

- **Dataset ID:** `ds_06c76e3c_e9ee0f4a+focus_1994a044_8b5a6b46`
- **Split evaluated:** `test` (`n=306`: `13` good, `293` bad; origins: `{'real': 306}`)
- **Evaluated at:** `2026-12-06T13:25:26Z`

## Class Support & Dataset Warnings
- **Warning:** Low positive support on 'test' split: only 13 good example(s) vs 293 bad example(s); good-class precision/recall/F1 and bootstrap intervals have high variance.
- Held-out test sources were kept whole (`0` train/test source overlap); classes were not artificially rebalanced.

## Side-by-Side Comparison (`test` split)

| Metric | Rules Baseline (`rules_baseline`) | Fact Model |
|---|---|---|
| Threshold | 0.5000 | 0.5000 |
| Predicted Keep / Reject | 72 / 234 | 54 / 252 |
| Confusion (TP / FP / TN / FN) | 4 / 68 / 225 / 9 | 8 / 46 / 247 / 5 |
| Precision (`good` class) | 0.0556 | 0.1481 |
| Precision 95% Bootstrap CI (1,000, seed=7) | [0.0130, 0.1111] | [0.0577, 0.2500] |
| Recall (`good` class) | 0.3077 | 0.6154 |
| Recall 95% Bootstrap CI (1,000, seed=7) | [0.0769, 0.5882] | [0.3333, 0.8825] |
| F1 (`good` class) | 0.0941 | 0.2388 |
| Accuracy | 0.7484 | 0.8333 |
| Bad-Class Specificity (`bad` recall) | 0.7679 | 0.8430 |
| Macro F1 | 0.4740 | 0.5726 |
| Decision D10 Targets (P >= 0.90, R >= 0.70) | NOT MET | NOT MET |

## Verdict
**Result:** the model beats the rules on precision with recall within 0.05, so it becomes the default.

## Rejection Recall by `bad_reason`

| `bad_reason` | Support | Baseline Rejected | Baseline Recall | Model Rejected | Model Recall |
|---|---:|---:|---:|---:|---:|
| `page_text` | 2 | 1 | 0.5000 | 2 | 1.0000 |
| `question` | 12 | 8 | 0.6667 | 12 | 1.0000 |
| `cut_off` | 30 | 24 | 0.8000 | 30 | 1.0000 |
| `how_to_advice` | 50 | 25 | 0.5000 | 47 | 0.9400 |
| `advertising` | 31 | 28 | 0.9032 | 21 | 0.6774 |
| `vague_reference` | 59 | 51 | 0.8644 | 44 | 0.7458 |
| `off_topic` | 47 | 46 | 0.9787 | 37 | 0.7872 |
| `no_detail` | 62 | 42 | 0.6774 | 54 | 0.8710 |

## Per-Source Breakdown

| `source_id` | Total | Good | Bad | Baseline P / R | Model P / R |
|---|---:|---:|---:|---|---|
| `burckhardt_compression_news` | 83 | 9 | 74 | 0.6667 / 0.2222 | 0.2609 / 0.6667 |
| `doe_newsroom` | 49 | 0 | 49 | n/a / n/a | 0.0000 / n/a |
| `fs_elliott_news` | 51 | 3 | 48 | 0.0645 / 0.6667 | 0.2857 / 0.6667 |
| `quincy_compressor_blog` | 123 | 1 | 122 | 0.0000 / 0.0000 | 0.0000 / 0.0000 |
