# The fact brain

The fact brain decides which sentences of an article become its key facts. It only selects. It never writes, rewrites or shortens a sentence with a model; the one change a stored sentence gets is the existing cut to 200 characters in `atlas/extract.py`.

Status on 2026-12-06: `fact_scorer_v1` is trained on the real labels (dataset `ds_06c76e3c_e9ee0f4a`) and evaluated on the held-out test split. It does not pass the team's check against the rules (decision D10), so `fact_brain` stays `rules` and the rules remain the default. Full numbers are in [brain_results.md](brain_results.md); the reading of them is under Results below.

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
- **Current Stage 4 handoff state:** All four annotator files (`nikhil`, `parth`, `ragini`, `sachi`) remain untouched under `labelling/labels/`, while approved working labels for training live under `labelling/final_labels/` (`0.0%` binary disagreement across `30` shared items, `100%` `bad_reason` agreement on `29` shared non-unsure `bad` items), producing `labelling/dataset.json` (`ds_06c76e3c_e9ee0f4a`, `743` train / `156` real-only holdout test across `4` whole sources; `0` UI decisions while Databricks auth is unconfigured). The model was retrained on this dataset on 2026-12-06; see Results.

### Evaluator (`atlas/brain/evaluate.py`, Parth)

- **Purpose & inputs:** Scores or reads `PredictionsFile` (`labelling/predictions/fact_scorer_v1.json`) and/or `rules_baseline` (`baseline_predictions(pool)`) against the held-out real `test` partition of `labelling/dataset.json` (`test` items must all be `origin == "real"`). Missing model weights, invalid/empty predictions, or mismatched/missing IDs raise `EvaluatorError` (CLI exit code `2`).
- **Required artefacts:** `labelling/dataset.json` (`ds_06c76e3c_e9ee0f4a`), `tools/label/pool.js` (for baseline), and once retrained by Sachi, `labelling/predictions/fact_scorer_v1.json` (or `atlas/brain/weights/fact_scorer_v1.joblib` + `fact_scorer_v1.json`). Since 2026-12-06, `atlas/brain/weights/fact_scorer_v1.joblib` and `fact_scorer_v1.json` hold the model retrained on `ds_06c76e3c_e9ee0f4a`, and [docs/brain_results.md](brain_results.md) holds its evaluation.
- **Metrics & definitions (`good` = positive, `keep == True` = predicted positive):**
  - Mandatory: confusion counts (`tp`, `fp`, `tn`, `fn`), precision (`TP / (TP + FP)`), recall (`TP / (TP + FN)`), F1, accuracy, deterministic 95% bootstrap intervals (`1,000` resamples, `seed=7`) for precision and recall, per-`bad_reason` rejection recall, per-`source_id` precision/recall, and Decision D10 verdict comparison against `rules_baseline` (beats precision with recall within `0.05`).
  - Supplementary: per-class (`good`/`bad`) precision, recall, F1, support, macro F1, sample-weighted metrics (`weights_uniform=True` on real-only `test` where `weight=3.0`), low-positive-support warnings (`< 30` positives), and privacy-safe error IDs.
- **Test-set limits:** `ds_06c76e3c_e9ee0f4a` holds `156` real test items across `4` whole sources with only `6` `good` vs `150` `bad` examples (`4` sources). No records are rebalanced across sources; confidence intervals and low-support warnings reflect that small positive count honestly.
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

`python -m atlas.brain.train` reads the dataset and picks the regularisation strength C from 0.1 to 10 by 5-fold cross-validation grouped by source. It then scores every train sentence with a model that never saw that sentence's source (out-of-fold scores) and reads the threshold on the real train sentences only: the smallest score at which precision is 0.90 or more. The made-up sentences are left out of that step because they are much easier than real ones and would push the threshold too low. If 0.90 cannot be reached, the threshold stays at 0.5 and the model card says `target_precision_reached: false`. Probabilities are calibrated (sigmoid) when each class has at least 100 train examples. The final model is fitted on all of train. The test split is only scored, for the predictions file. Same data and seed give the same weights.

Outputs: `atlas/brain/weights/fact_scorer_v1.joblib`, the model card `fact_scorer_v1.json`, and `labelling/predictions/fact_scorer_v1.json` for Parth's evaluator.

## Speed

Measured in the cloud sandbox with the hashing stand-in for the embedding: rules and grammar features for 3,000 sentences take about 4 seconds, and a 30-sentence article about 0.05 seconds. Nikhil measured the real embedding at about 220 sentences a second, which adds about 14 seconds for 3,000 sentences. Both are inside the targets (90 seconds and 0.5 seconds); this needs confirming on the laptop.

## Results

Model `fact_scorer_v1`, trained 2026-12-06 on `ds_06c76e3c_e9ee0f4a` at commit 604c29f, with the real all-MiniLM-L6-v2 embedding. Train had 743 sentences: 143 real (34 good, 109 bad, from 2 sources) and 600 made-up. C = 0.1, calibrated.

### Validation (real train sentences, out of fold)

Precision 0.54 and recall 0.59 on the 143 real train sentences, each scored by a model that had not seen its source. Precision 0.90 was never reached at any threshold, so the threshold stayed at 0.5.

### Hidden test (156 real sentences from 4 sources, 6 good)

Only 6 of the 156 test sentences are good, so every good-class number below has a very wide 95% bootstrap interval (1,000 resamples, seed 7) and should be read as a rough direction, not a measurement. The split was kept as built, with whole sources held out and no rebalancing.

| | Rules baseline | fact_scorer_v1 |
|---|---|---|
| Kept / rejected | 70 / 86 | 10 / 146 |
| TP / FP / TN / FN | 4 / 66 / 84 / 2 | 2 / 8 / 142 / 4 |
| Precision (95% CI) | 0.06 (0.01 to 0.11) | 0.20 (0.00 to 0.50) |
| Recall (95% CI) | 0.67 (0.20 to 1.00) | 0.33 (0.00 to 0.80) |
| Bad sentences rejected | 0.56 | 0.95 |

The model keeps far less junk than the rules: it rejects 142 of the 150 bad sentences where the rules reject 84. It also finds fewer of the good ones (2 of 6 against 4 of 6). D10 asks for better precision with recall no more than 0.05 lower, so the model fails it and the rules stay the default. Neither the rules nor the model is near the targets of precision 0.90 and recall 0.70.

By bad code, every test sentence labelled `page_text`, `question`, `cut_off`, `how_to_advice` or `no_detail` is rejected. The hard rules catch 49 of the 56 in the first four codes before the model sees them; the 32 `no_detail` sentences are almost all rejected by the model itself (30 of 32). Its weak codes are `advertising` (8 of 11), `off_topic` (24 of 27) and `vague_reference` (22 of 24). By source, all 8 wrong keeps come from the DOE newsroom (5), Quincy (2) and Burckhardt (1).

### Five real mistakes

1. Kept, labelled advertising (r_0018, Quincy, score 0.69): "Quincy Compressor offers vacuum pump solutions for manufacturing, food and beverage processing, healthcare..." It has a named company and a list, which looks like a fact to the model; there is no event.
2. Kept, labelled off-topic (r_0286, DOE, 0.73): a sentence about a joint FERC and NERC report on the power grid. Named organisations and a report read as news, but the topic is not compressors. The made-up off-topic examples are about bakeries and toy shops, so the model never learned that energy policy is off-topic for us.
3. Kept, labelled advertising (r_0119, DOE, 0.81): a bullet about the Energy Secretary at a pipeline groundbreaking in April 2026. Same problem as 2.
4. Rejected, labelled good (r_0082, Burckhardt, 0.46): "Burckhardt Compression has secured two orders for the Boaventura Energy Complex, a major Petrobras project in Brazil..." A clear fact that missed the threshold by 0.04.
5. Rejected by the hard rules, labelled good (r_0213, Burckhardt): "The Board of Directors has appointed <PERSON> as President Systems Division..." The `<PERSON>` rule rejects it as `cut_off`, as the guide says it should, but the test label is good.

Three of the six good test labels disagree with rulings in `docs/labelling_guide.md`: r_0213 has a `<PERSON>` placeholder (the guide says `cut_off`), r_0155 ("The orders mark an important milestone in the company's strategy...") is the guide's own example of `vague_reference`, and r_0061 ("Food processors rely on vacuum pumps...") is the same kind of general explainer that was ruled `no_detail` for r_0030. Each was labelled by one person. The model rejects all three. They are left as they are here, since changing test labels after seeing results is a team decision, but if the team confirms the guide's rulings the test set would have 3 good sentences, of which the model finds 2 and misses r_0082 by 0.04.

### Next step

The results point to the training data rather than the model type:

- More real good sentences, from more sources. Train has 34 real good from only 2 sources. Labelling the `kept_by_rules` sentences from the sources that are not yet in train would help most.
- Made-up off-topic examples that look like ours: energy policy, power grids, government programmes and pipelines, which is what the DOE newsroom produces. The current off-topic examples are shops and bakeries.
- Click decisions from the Facts page (`--include-decisions`) once Databricks access is set up, since those are real sentences from every source.
- A team decision on the three test labels above.

Retrain and re-run the evaluator after any of these. The model only becomes the default if it passes D10.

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

## Results, second round (2026-12-06): a bigger, focused test set

**Why.** The first test split came from a random pool and held only 6 good sentences, so no number meant much (model P 0.20 / R 0.33 vs rules 0.06 / 0.67). We built a second pool of 150 sentences from the held-out test sources only (`tools/label/build_focus_pool.py`): compressor and industry keywords, sentences already labelled excluded, chosen by a rule and a seed, never by a model score.

**Who labelled it, and how that was checked.** Nikhil did not have time to label 150 sentences, so Claude (the AI assistant) labelled them blind, following `docs/labelling_guide.md` strictly (`labelling/focus_labels_claude/labels_claude.json`). To check this was safe, Claude first labelled 100 older sentences (25 sampled from the team's good, 75 from the team's bad, shuffled; ids in `labelling/calib_ids.json`) without looking at the team labels, then compared (`labelling/focus_labels_claude/calibration.py`): **91% agreement, kappa 0.74**. Of Claude's 18 good sentences the team agreed on 17; Claude missed 8 of the team's 25 good ones, so Claude is the stricter labeller (the misses are mostly "the company ...", "The Z range ..." sentences and the two `<PERSON>` sentences the team accepted against the guide). These 150 labels are therefore AI-assisted, not human, and the test set should be described that way. The 150 sentences are added to the test split (`tools/label/add_focus_to_dataset.py`); train is unchanged apart from the new synthetic examples.

**Training change.** 14 energy and public-policy off-topic templates were added to `data/brain/make_synthetic.py` (grid, pipelines, DOE funding), because 5 of the 8 false keeps in round one were DOE sentences. The old dataset is kept as `labelling/dataset_v1.json`.

**Result on the 306 real test sentences (13 good, 293 bad):**

| | Precision | Recall | Accuracy |
|---|---|---|---|
| Rules | 0.056 (CI 0.01 to 0.11) | 0.31 (0.08 to 0.59) | 0.75 |
| Model | 0.148 (0.06 to 0.25) | 0.62 (0.33 to 0.88) | 0.83 |

The evaluator's D10 verdict is that the model beats the rules (higher precision, and recall is higher too). **The absolute targets (precision 0.90, recall 0.70) are not met**: the model still keeps 46 of 293 bad sentences. Only 13 test sentences are good, so every interval is wide. Full tables are in `docs/brain_results.md`.
