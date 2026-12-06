# Fact Brain Evaluation Results

- **Dataset ID:** `ds_06c76e3c_e9ee0f4a`
- **Split evaluated:** `test` (`n=156`: `6` good, `150` bad; origins: `{'real': 156}`)
- **Evaluated at:** `2026-12-06T11:32:39Z`

## Class Support & Dataset Warnings
- **Warning:** Low positive support on 'test' split: only 6 good example(s) vs 150 bad example(s); good-class precision/recall/F1 and bootstrap intervals have high variance.
- Held-out test sources were kept whole (`0` train/test source overlap); classes were not artificially rebalanced.

## Side-by-Side Comparison (`test` split)

| Metric | Rules Baseline (`rules_baseline`) | Fact Model |
|---|---|---|
| Threshold | 0.5000 | 0.5000 |
| Predicted Keep / Reject | 70 / 86 | 10 / 146 |
| Confusion (TP / FP / TN / FN) | 4 / 66 / 84 / 2 | 2 / 8 / 142 / 4 |
| Precision (`good` class) | 0.0571 | 0.2000 |
| Precision 95% Bootstrap CI (1,000, seed=7) | [0.0128, 0.1143] | [0.0000, 0.5000] |
| Recall (`good` class) | 0.6667 | 0.3333 |
| Recall 95% Bootstrap CI (1,000, seed=7) | [0.2000, 1.0000] | [0.0000, 0.8000] |
| F1 (`good` class) | 0.1053 | 0.2500 |
| Accuracy | 0.5641 | 0.9231 |
| Bad-Class Specificity (`bad` recall) | 0.5600 | 0.9467 |
| Macro F1 | 0.4086 | 0.6047 |
| Decision D10 Targets (P >= 0.90, R >= 0.70) | NOT MET | NOT MET |

## Verdict
**Result:** the model does not, so the rules stay the default.

## Rejection Recall by `bad_reason`

| `bad_reason` | Support | Baseline Rejected | Baseline Recall | Model Rejected | Model Recall |
|---|---:|---:|---:|---:|---:|
| `page_text` | 2 | 1 | 0.5000 | 2 | 1.0000 |
| `question` | 5 | 1 | 0.2000 | 5 | 1.0000 |
| `cut_off` | 16 | 10 | 0.6250 | 16 | 1.0000 |
| `how_to_advice` | 33 | 9 | 0.2727 | 33 | 1.0000 |
| `advertising` | 11 | 8 | 0.7273 | 8 | 0.7273 |
| `vague_reference` | 24 | 16 | 0.6667 | 22 | 0.9167 |
| `off_topic` | 27 | 26 | 0.9630 | 24 | 0.8889 |
| `no_detail` | 32 | 13 | 0.4062 | 32 | 1.0000 |

## Per-Source Breakdown

| `source_id` | Total | Good | Bad | Baseline P / R | Model P / R |
|---|---:|---:|---:|---|---|
| `burckhardt_compression_news` | 26 | 3 | 23 | 0.6667 / 0.6667 | 0.0000 / 0.0000 |
| `doe_newsroom` | 31 | 0 | 31 | n/a / n/a | 0.0000 / n/a |
| `fs_elliott_news` | 32 | 2 | 30 | 0.0690 / 1.0000 | 1.0000 / 1.0000 |
| `quincy_compressor_blog` | 67 | 1 | 66 | 0.0000 / 0.0000 | 0.0000 / 0.0000 |
