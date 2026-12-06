# The fact brain

The fact brain decides which sentences of an article become its key facts. It only selects. It never writes, rewrites or shortens a sentence with a model; the one change a stored sentence gets is the existing cut to 200 characters in `atlas/extract.py`.

Status on 2026-12-05: the code, tests, made-up training data and labelling guide are in. The real model has not been trained yet, because the embedding model has to run on a laptop with internet access the first time. The results section below stays empty until Parth's evaluator has run on the hidden test split.

## How it works

1. Candidates. `_candidate_sentences` in `atlas/extract.py` takes every sentence of the cleaned article that has at least 20 characters, is not boilerplate, is not all capitals and is not a piece of the title. Names are removed again and each sentence is cut to 200 characters.
2. Hard rules (`atlas/brain/rules.py`). Narrow rules reject what is clearly not a fact and name the reason: `question`, `how_to_advice`, `advertising`, `vague_reference`, `cut_off`, `page_text`. A rejected sentence gets score 0.
3. Features. Each remaining sentence becomes the 384-number embedding from `atlas/brain/embed.py` (all-MiniLM-L6-v2, Apache-2.0, not retrained) plus 20 grammar features from spaCy (`atlas/brain/features.py`).
4. Score. A logistic regression gives a score from 0 to 1. A sentence is kept when its score is at or above the threshold; otherwise its reason is `low_score`.
5. Selection. `select_facts` sorts by score, drops near copies (RapidFuzz `token_set_ratio` 92 or more), stores the best 6 as `fact_candidates` and the best 3 kept ones as `key_facts`. `fact_model` records the model name.

Mode `rules` (the default) runs today's code line for line. Mode `brain` needs the weights and the embedding model; if either is missing, `configure` raises `BrainNotAvailable` and the run stops. There is no fallback.

## Data

- `data/brain/synthetic.json`: 300 good and 300 bad made-up sentences with invented company names, built by `data/brain/make_synthetic.py` (seed 7). The bad ones cover all eight codes (37 or 38 each); 154 are hard negatives that contain numbers or event verbs.
- `labelling/dataset.json` (Parth): the real labelled sentences, split into train and test, plus the synthetic ones as train with lower weight.

### Dataset builder (`atlas/brain/dataset.py`, Parth)

- **Schema & discovery:** Validates `PoolFile`, `LabelsFile` (discovered from `--labels` or `labelling/labels/labels_*.json`), and `SyntheticFile` against `atlas.models`, outputting `DatasetFile` (`docs/schemas/DatasetFile.schema.json`). Duplicate annotations, mismatched `pool_id`, wrong `assigned_to`, invalid labels, or missing files fail explicitly.
- **Agreement (`agreement_report`):** Computes pairwise percent agreement and binary Cohen's kappa across comparable (`good`/`bad`) votes on the 30 shared (`assigned_to == "all"`) items; returns `None` rather than inventing a score when overlap is zero or single-class. Shared ties and `< 2` non-unsure votes are excluded and listed; unique `unsure` items are excluded and counted. Exits with code `2` (`"fix the guide and relabel these"`) if shared or pairwise disagreement exceeds `20%`.
- **Splitting & leakage prevention:** `test` contains `origin == "real"` items only (`synthetic` and `decision` are always `train`). Real items are split deterministically (`seed=7`) by **whole `source_id`** so no source appears in both `train` and `test`, holding out at least 2 whole sources in `test` while targeting a 50/50 split stratified by `group`; fails clearly if fewer than 3 distinct sources exist.
- **Sample weights:** `real = 3.0`, `decision = 2.0`, `synthetic = 1.0`.
- **CLI usage:** `python -m atlas.brain.dataset --pool labelling/pool_real.json --synthetic data/brain/synthetic.json --out labelling/dataset.json [--include-decisions]` (reads/writes Volume paths via `atlas.storage` by default, or local path with `--local-out` during Decision D1 training because `atlas/brain/train.py` currently reads local `labelling/dataset.json`).
- **Current Stage 4 local state:** All four annotator files (`nikhil`, `parth`, `ragini`, `sachi`) are collected under `labelling/labels/` (`labels_parth_revised.json` adds Parth's guide-aligned revision) and provisionally reconciled under `labelling/final_labels/` (`0.0%` binary disagreement across `30` shared items, `100%` `bad_reason` agreement on `29` shared non-unsure `bad` items), producing local `labelling/dataset.json` (`ds_06c76e3c_fad46e45`, `743` train / `156` real-only holdout test across `4` whole sources; `0` UI decisions while Databricks auth is unconfigured). Provisional label decisions remain documented in `labelling/reports/provisional_labelling_decisions.md` pending Nikhil's review.

### Evaluator (`atlas/brain/evaluate.py`, Parth)

- **Purpose & inputs:** Scores or reads `PredictionsFile` (`labelling/predictions/fact_scorer_v1.json`) and/or `rules_baseline` (`baseline_predictions(pool)`) against the held-out real `test` partition of `labelling/dataset.json` (`test` items must all be `origin == "real"`). Missing model weights, invalid/empty predictions, or mismatched/missing IDs raise `EvaluatorError` (CLI exit code `2`).
- **Required artefacts:** `labelling/dataset.json` (`ds_06c76e3c_fad46e45`), `tools/label/pool.js` (for baseline), and once retrained by Sachi, `labelling/predictions/fact_scorer_v1.json` (or `atlas/brain/weights/fact_scorer_v1.joblib` + `fact_scorer_v1.json`). Currently `atlas/brain/weights/fact_scorer_v1.json` holds the Day-1 `synthetic_v1` weights (`synthetic_only: true`), so real-data model evaluation in [docs/brain_results.md](brain_results.md) is **pending** Sachi's retrain.
- **Metrics & definitions (`good` = positive, `keep == True` = predicted positive):**
  - Mandatory: confusion counts (`tp`, `fp`, `tn`, `fn`), precision (`TP / (TP + FP)`), recall (`TP / (TP + FN)`), F1, accuracy, deterministic 95% bootstrap intervals (`1,000` resamples, `seed=7`) for precision and recall, per-`bad_reason` rejection recall, per-`source_id` precision/recall, and Decision D10 verdict comparison against `rules_baseline` (beats precision with recall within `0.05`).
  - Supplementary: per-class (`good`/`bad`) precision, recall, F1, support, macro F1, sample-weighted metrics (`weights_uniform=True` on real-only `test` where `weight=3.0`), low-positive-support warnings (`< 30` positives), and privacy-safe error IDs.
- **Test-set limits:** `ds_06c76e3c_fad46e45` holds `156` real test items across `4` whole sources with only `6` `good` vs `150` `bad` examples (`4` sources). No records are rebalanced across sources; confidence intervals and low-support warnings reflect that small positive count honestly.
- **How Sachi runs evaluation after retraining (`python -m atlas.brain.train`):**
  ```
  python -m atlas.brain.evaluate --predictions labelling/predictions/fact_scorer_v1.json --baseline tools/label/pool.js --dataset labelling/dataset.json --write-doc docs/brain_results.md
  ```
  (Or `--weights atlas/brain/weights/fact_scorer_v1.joblib` in place of `--predictions` to score the held-out `test` split directly via `atlas.brain`.)

### Blocked screen (`web/api/routes_blocked.py`, `web/src/pages/Blocked.jsx`, Parth)

- **Purpose:** Displays coverage gathered for companies whose own websites block automated reading (`atlas/blocked.py`) and lets team reviewers mark each story `Correct`, `Wrong`, or `Unsure`, or toggle visibility of `Wrong` stories.
- **How blocked records are identified & loaded:** `GET /api/blocked` (latest run) and `GET /api/blocked/{run_id}` read validated `BlockedReport` JSON files from Databricks Volume (`blocked/<run_id>/<company_id>.json`), merge live decisions from `settings/blocked_reviews.json` (`atlas.review.load_blocked_reviews`), and resolve referenced `item_ids` to `key_facts` from `output/poc_<run_id>.json` when available. `POST /api/blocked/review` validates `{story_id, status, by}` and persists via `atlas.review.save_blocked_review`.
- **UI & compliance guardrails:** Renders grades (`Official filing`, `Read from another website`, `Headline only`), plain-language `why_not_read` reasons, readable third-party `<SourceLink>`s, `"<Company>'s website blocked us: <url> (not opened)"` non-interactively (no unblock/retry/open action), and calm empty states (`"No coverage found for this company. The search returned nothing we may read."`).
- **Limits / unresolved dependencies:** Live blocked reports only populate once Nikhil's blocked pipeline has run with Firecrawl search enabled (`blocked/<run_id>/` in Volume); local-only runs without Databricks credentials stay in the empty state.

### Facts score bars & rejected candidates (`P6b`, `web/src/pages/Facts.jsx`, `web/api/server.py`, Parth)

- **Decision D9 & provenance gate:** `GET /api/facts` now returns `brain` provenance metadata alongside `decisions` by inspecting `atlas/brain/weights/fact_scorer_v1.joblib`, `fact_scorer_v1.json`, `labelling/dataset.json` (`dataset_id`), `labelling/predictions/fact_scorer_v1.json`, and `docs/brain_results.md`. `provenance_valid` (`synthetic_only == false`, dataset ID match, predictions `model`/`threshold`/test-ID match) is tracked separately from `evaluation_status` (`pending` | `passed` | `failed`) and `approved_as_default` (`true` only when real-data evaluation beats rules baseline on precision with recall within `0.05`). Note schema gap: `PredictionsFile` (`atlas/models.py`) currently lacks `dataset_id`/`trained_at` fields, so identical-threshold retrains cannot be distinguished without an additive `PredictionsFile` update.
- **Score display & toggle (`web/src/pages/Facts.jsx`):**
  - Rule-selected facts (`!item.fact_model`) render identically to prior builds.
  - When real-data provenance is verified and an item carries `fact_model`, kept facts show `"selected by a scoring model"` plus a probability score bar (`FactCandidate.score` from `OutputEnvelope` and `brain.threshold`), and a `"Show rejected candidates"` toggle displays `kept === false` candidates with plain-language reasons distinguishing hard-rule rejections (`question`, `how_to_advice`, `advertising`, `vague_reference`, `cut_off`, `page_text` at `0.00`) from model-threshold rejections (`low_score`) — or an honest empty state if no candidates were rejected.
  - While real-data weights/evaluation are pending (`synthetic_only: true` on `synthetic_v1`, `predictions_present: false`), `Facts.jsx` renders an honest pending/unavailable status banner and withholds score bars so synthetic-only scores are never presented as real-data model results.
- `tests/fixtures/brain_examples.json`: 87 real sentences (parent4.md 4.1 and the labelling pool) used only to test the rules. On it the rules reject none of the 31 good sentences and catch 52 of 55 bad ones with the right code.

## Training

`python -m atlas.brain.train` reads the dataset, picks the regularisation strength C from 0.1 to 10 by 5-fold cross-validation grouped by source, then holds out a quarter of the train sources to pick the threshold: the smallest score at which precision is 0.90 or more. Probabilities are calibrated (sigmoid) when each class has at least 100 train examples. The final model is fitted on all of train. The test split is only scored, for the predictions file. Same data and seed give the same weights.

Outputs: `atlas/brain/weights/fact_scorer_v1.joblib`, the model card `fact_scorer_v1.json`, and `labelling/predictions/fact_scorer_v1.json` for Parth's evaluator.

## Speed

Measured in the cloud sandbox with the hashing stand-in for the embedding: rules and grammar features for 3,000 sentences take about 4 seconds, and a 30-sentence article about 0.05 seconds. Nikhil measured the real embedding at about 220 sentences a second, which adds about 14 seconds for 3,000 sentences. Both are inside the targets (90 seconds and 0.5 seconds); this needs confirming on the laptop.

## Results

Pending the first real training run and Parth's evaluator. This section will hold precision and recall for the rules baseline and the model on the hidden test, recall of rejection per bad code, per-source numbers, five real mistakes, and the next step if precision 0.90 or recall 0.70 is missed.

## Known limits

- The `<PERSON>` rule (team rule in sachi4.md) rejects every sentence that still holds a removed name. The scrubber sometimes removes company words too ("<PERSON> Copco"), so some real news is lost. In the labelling pool 23 of the 300 sentences contain `<PERSON>`, 15 of them ones the old rules kept.
- `vague_reference` treats any capitalised word as a name, so "He grew up in Colorado" passes the rules and is left to the model.
- Sales language next to a number or a news verb is left to the model on purpose, so dated press-release sentences are not lost.

## How to retrain

```
python data/brain/make_synthetic.py
python -m atlas.brain.train --synthetic-only
python -m atlas.brain.train
python -m pytest tests/test_brain_*.py tests/test_extract_brain.py tests/test_synthetic.py -q
```

The second command is for the first day only. The third needs `labelling/dataset.json`. Add `--include-decisions` once clicks from the Facts page are in the dataset.
