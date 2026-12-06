# Fact Brain Evaluation Results

- **Dataset ID:** `ds_06c76e3c_e9ee0f4a`
- **Split evaluated:** `test` (`n=156`: `6` good, `150` bad; origins: `{'real': 156}`)
- **Evaluated at:** `2026-12-06T11:10:09Z`
- **Model status:** **PENDING** — No real-data predictions or weights supplied; awaiting Sachi's retraining run on labelling/dataset.json.

## Class Support & Dataset Warnings
- **Warning:** Low positive support on 'test' split: only 6 good example(s) vs 150 bad example(s); good-class precision/recall/F1 and bootstrap intervals have high variance.
- Held-out test sources were kept whole (`0` train/test source overlap); classes were not artificially rebalanced.

## Side-by-Side Comparison (`test` split)

| Metric | Rules Baseline (`rules_baseline`) | Fact Model |
|---|---|---|
| Threshold | 0.5000 | PENDING |
| Predicted Keep / Reject | 70 / 86 | PENDING |
| Confusion (TP / FP / TN / FN) | 4 / 66 / 84 / 2 | PENDING |
| Precision (`good` class) | 0.0571 | PENDING |
| Precision 95% Bootstrap CI (1,000, seed=7) | [0.0128, 0.1143] | PENDING |
| Recall (`good` class) | 0.6667 | PENDING |
| Recall 95% Bootstrap CI (1,000, seed=7) | [0.2000, 1.0000] | PENDING |
| F1 (`good` class) | 0.1053 | PENDING |
| Accuracy | 0.5641 | PENDING |
| Bad-Class Specificity (`bad` recall) | 0.5600 | PENDING |
| Macro F1 | 0.4086 | PENDING |
| Decision D10 Targets (P >= 0.90, R >= 0.70) | NOT MET | PENDING |

## Verdict
**Result:** Pending Sachi's real-data training run (`python -m atlas.brain.train`); `rules` remains the default.

## Rejection Recall by `bad_reason`

| `bad_reason` | Support | Baseline Rejected | Baseline Recall | Model Rejected | Model Recall |
|---|---:|---:|---:|---:|---:|
| `page_text` | 2 | 1 | 0.5000 | PENDING | PENDING |
| `question` | 5 | 1 | 0.2000 | PENDING | PENDING |
| `cut_off` | 16 | 10 | 0.6250 | PENDING | PENDING |
| `how_to_advice` | 33 | 9 | 0.2727 | PENDING | PENDING |
| `advertising` | 11 | 8 | 0.7273 | PENDING | PENDING |
| `vague_reference` | 24 | 16 | 0.6667 | PENDING | PENDING |
| `off_topic` | 27 | 26 | 0.9630 | PENDING | PENDING |
| `no_detail` | 32 | 13 | 0.4062 | PENDING | PENDING |

## Per-Source Breakdown

| `source_id` | Total | Good | Bad | Baseline P / R | Model P / R |
|---|---:|---:|---:|---|---|
| `burckhardt_compression_news` | 26 | 3 | 23 | 0.6667 / 0.6667 | PENDING |
| `doe_newsroom` | 31 | 0 | 31 | n/a / n/a | PENDING |
| `fs_elliott_news` | 32 | 2 | 30 | 0.0690 / 1.0000 | PENDING |
| `quincy_compressor_blog` | 67 | 1 | 66 | 0.0000 / 0.0000 | PENDING |
