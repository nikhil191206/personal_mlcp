# Parth Stage 4 Label & Dataset Handoff

## 1. Executive Summary

Parth's Stage 4 real-data labelling handoff (`P2` + agreed label review + `dataset.json` build) is prepared for Sachi's real-data retraining following Sachi's review and discussion with Nikhil.

- All `300` real sentences in [`tools/label/pool.js`](../../tools/label/pool.js) (`pool_06c76e3c`) are covered cleanly (`299` resolved `good`/`bad`, `1` unique `unsure` [`r_0131`] cleanly excluded).
- **Provenance separation:** Original annotator files in `labelling/labels/` (`labels_parth.json`, `labels_sachi.json`, `labels_ragini.json`, `labels_nikhil.json`) remain **untouched**; decision records live in [`provisional_labelling_decisions.md`](provisional_labelling_decisions.md); accepted working labels for training live in `labelling/final_labels/`.
- Final working copies under `labelling/final_labels/` maintain **100.0%** binary agreement on the `30` shared items (`0.0%` disagreement, `kappa=1.0000` on all 6 pairs, `needs_relabel=false`) and **29/29** shared non-unsure `bad_reason` agreement.
- Validated dataset `ds_06c76e3c_e9ee0f4a` has been built to [`labelling/dataset.json`](../dataset.json) (`743` train [`334 good, 409 bad`], `156` real-only holdout test [`6 good, 150 bad`] across `4` whole sources, zero source leakage). **Model retraining and real-data evaluation have not run yet.**

---

## 2. Files Created & Role Summary

### Final Reviewed Label Files (`labelling/final_labels/`)
Original files under `labelling/labels/` were **not** overwritten or deleted.

| Final File | Derived From (Untouched) | Total | `good` | `bad` | `unsure` | Edits Applied |
|---|---|---:|---:|---:|---:|---|
| `labelling/final_labels/labels_parth.json` | `labels_parth_revised.json` (from untouched `labels_parth.json`) | 97 | 8 | 89 | 0 | 12 (4 shared `bad_reason` fixes, 6 borderline `good`->`bad`, `r_0214` `no_detail`->`vague_reference`, and Sachi-approved `r_0298` `good`->`bad/no_detail`) |
| `labelling/final_labels/labels_sachi.json` | `labelling/labels/labels_sachi.json` | 97 | 16 | 81 | 0 | 10 (shared items `r_0001`–`r_0030` only: 6 binary + 4 `bad_reason`) |
| `labelling/final_labels/labels_ragini.json` | `labelling/labels/labels_ragini.json` | 98 | 9 | 89 | 0 | 3 (shared `bad_reason` only; `0` binary changes) |
| `labelling/final_labels/labels_nikhil.json` | `labelling/labels/labels_nikhil.json` | 98 | 10 | 86 | 2 | 13 (shared items only; `r_0014` and `r_0131` preserved as `unsure`) |

### Documentation & Reports (`labelling/reports/`)
- [`provisional_labelling_decisions.md`](provisional_labelling_decisions.md) — complete log of every provisional decision, Guide criterion/precedence applied, alternatives considered, and exact reversibility steps.
- [`PARTH_STAGE4_LABEL_HANDOFF.md`](PARTH_STAGE4_LABEL_HANDOFF.md) — this handoff summary for Nikhil and downstream Stage 4 work.
- Existing Stage 4 reports preserved: `disagreement_audit.md`, `team_adjudication.md`, `parth_label_correction_report.md`, `final_four_person_adjudication.md`.

### Built Dataset
- `labelling/dataset.json` (`ds_06c76e3c_e9ee0f4a`, built with `--local-out`, `--seed 7`).

---

## 3. Agreement Diagnostics: Before vs. After Provisional Adjudication

Evaluated over all `30` shared sentences (`r_0001`–`r_0030`) using `atlas.brain.dataset.agreement_report`:

| Metric | Pre-Adjudication (`parth_revised` baseline) | Post-Adjudication (`labelling/final_labels/`) |
|---|---:|---:|
| Comparable shared items | 30 / 30 | 30 / 30 |
| Shared binary disagreements | 7 (`23.33%`) | 0 (`0.0%`) |
| Max pairwise disagreement | `24.14%` (`nikhil vs sachi`, 7/29) | `0.0%` |
| Pairwise Cohen's kappa range | `0.0978` – `1.0000` | `1.0000` across all 6 pairs |
| `needs_relabel` (>20% gate) | `true` (blocked dataset build) | `false` (gate passed) |
| Shared `bad_reason` exact agreement (non-unsure `bad`) | 8 / 22 (`7` all-4) | 29 / 29 (`28` all-4 + `r_0014`) |

- `nikhil vs parth`, `nikhil vs ragini`, `nikhil vs sachi`: `n=29`, `unsure_skipped=1` (`r_0014`), `agreement=100.0%`, `kappa=1.0000`.
- `parth vs ragini`, `parth vs sachi`, `ragini vs sachi`: `n=30`, `agreement=100.0%`, `kappa=1.0000`.

---

## 4. Dataset Verification Summary (`ds_06c76e3c_e9ee0f4a`)

Command executed:
```powershell
python -m atlas.brain.dataset `
  --pool tools/label/pool.js `
  --labels labelling/final_labels/labels_nikhil.json labelling/final_labels/labels_parth.json labelling/final_labels/labels_ragini.json labelling/final_labels/labels_sachi.json `
  --synthetic data/brain/synthetic.json `
  --local-out --out labelling/dataset.json --seed 7
```

Verified properties on [`labelling/dataset.json`](../dataset.json):
- **Schema**: Validates cleanly against `atlas.models.DatasetFile` (`guide_version=1`).
- **Resolution & exclusions**: `390` valid annotations -> `299` unique resolved real items (`excluded`: `tie=0`, `insufficient=0`, `unsure=1` [`r_0131`], `unlabelled=0`).
- **Splits & counts**:
  - `train`: `743` items (`334 good, 409 bad`) = `143` real (`34 good, 109 bad`, `weight=3.0`; `80 kept_by_rules, 63 rejected_by_rules`) + `600` synthetic (`300 good, 300 bad`, `weight=1.0`) + `0` user decisions.
  - `test`: `156` real-only items (`6 good, 150 bad`, `weight=3.0`; `70 kept_by_rules, 86 rejected_by_rules`).
  - *(Note: Moving `r_0298` [`airbestpractices_news`] from `good` to `bad/no_detail` updated real training counts from `35 good / 108 bad` to `34 good / 109 bad`; real test counts stay `6 good / 150 bad` without altering the deterministic whole-source holdout split.)*
- **Whole-source holdout & zero leakage**:
  - Train real sources (`2`): `airbestpractices_news` (`111`), `sullair_america_news` (`32`). (Plus `17` synthetic category source IDs -> `19` unique train groups, satisfying `atlas/brain/train.py` `>= 3` grouped CV constraint.)
  - Test holdout sources (`4`): `burckhardt_compression_news` (`26`), `doe_newsroom` (`31`), `fs_elliott_news` (`32`), `quincy_compressor_blog` (`67`).
  - Source overlap between `train` real sources and `test` holdout sources: **none (`0`)**.

---

## 5. Environment Notes & Items Flagged for Nikhil's Review

1. **Local vs. Databricks Volume write & `--include-decisions`**:
   - Running without `--local-out` / `atlas.storage` failed in this environment because Databricks workspace authentication credentials are not configured (`ValueError: default auth: cannot configure default credentials`).
   - Therefore `labelling/dataset.json` was built locally via `--local-out` (which matches `atlas/brain/train.py`'s local `DEFAULT_DATASET = ROOT / "labelling" / "dataset.json"`), and `--include-decisions` (`decisions=0`) was not loaded from Databricks Volume.
   - Once Databricks credentials are active in `.env`, re-running without `--local-out` (and adding `--include-decisions` if UI decisions exist on the Volume) will publish the dataset to `Volume:labelling/dataset.json`.
2. **Note on test-split positive count**: Real test holdout has `6 good` / `150 bad` (largely reflecting that `quincy_compressor_blog` [`67` items] and `doe_newsroom` [`31` items] skew overwhelmingly `bad`). Holdout selection was performed automatically by `atlas/brain/dataset.py` stratifying by rule group with `>= 2` holdout sources and zero leakage.
3. **Agreed label decisions applied for this working handoff (documented in [`provisional_labelling_decisions.md`](provisional_labelling_decisions.md))**:
   - **Shared `r_0018`:** Confirmed `bad / advertising`.
   - **Shared `r_0022`:** Retained `bad / off_topic` using the exact [`docs/labelling_guide.md`](../../docs/labelling_guide.md) criterion (`"not about compressors, air treatment or the companies we track"`, removing an earlier inaccurate quote).
   - **Parth borderline & `r_0298`:** Accepted Sachi's 10 shared/borderline updates (`r_0004`, `r_0022`, `r_0024`, `r_0030`, `r_0050`, `r_0054`, `r_0114`, `r_0186`, `r_0206`, `r_0238`) plus `r_0298` updated `good` -> `bad / no_detail`, and recorded the agreed guide policy clarification distinguishing generic promotional / evergreen corporate-profile descriptions from concrete news/profile facts.
   - **Nikhil's `unsure` (`r_0014`, `r_0131`)**: Preserved unchanged in `labelling/final_labels/labels_nikhil.json`.

---

## 6. Evaluator, Blocked Screen & Find More Sources Status

### Completed by Parth
- **Evaluator (`P3`)**: Implemented [atlas/brain/evaluate.py](../../atlas/brain/evaluate.py), [tests/test_evaluate.py](../../tests/test_evaluate.py) (`7` passed), and baseline run in [docs/brain_results.md](../../docs/brain_results.md) on `ds_06c76e3c_e9ee0f4a` (`rules_baseline`: `TP=4, FP=66, TN=84, FN=2`, `Precision=0.0571`, `Recall=0.6667`, `F1=0.1053`; real-data model retraining & evaluation remain **PENDING** Sachi's run).
- **Blocked screen & routes (`P5` + `P6a`)**:
  - Backend: [web/api/routes_blocked.py](../../web/api/routes_blocked.py) exposing `GET /api/blocked`, `GET /api/blocked/{run_id}`, and `POST /api/blocked/review`, included in [web/api/server.py](../../web/api/server.py) behind `Guard` middleware.
  - Frontend: [web/src/pages/Blocked.jsx](../../web/src/pages/Blocked.jsx), API helpers in [web/src/api.js](../../web/src/api.js), and `"Blocked"` (`/blocked`) sidebar/router entry in [web/src/App.jsx](../../web/src/App.jsx).
- **Find More Sources verification (`P6a`)**: Verified Ragini's [web/api/routes_search.py](../../web/api/routes_search.py) (`GET /api/search/credits`, `POST /api/sources/find`, `GET /api/sources/shortlist`, `POST /api/sources/add`) and [web/src/pages/FindSources.jsx](../../web/src/pages/FindSources.jsx) (`"Find more sources"` at `/find-sources`) are wired behind `Guard`, honor credit/settings checks, and build cleanly without modifying Ragini's search client, credit ledger, or access logic.
- **Facts score bars & rejected candidates (`P6b`, Decision D9)**: Implemented `_brain_provenance()` in [web/api/server.py](../../web/api/server.py) (`GET /api/facts` -> `{"decisions", "brain"}`), score bars (`ScoreBar`), `"selected by a scoring model"` badge, `"Show rejected candidates"` toggle (distinguishing hard-rule `0.00` codes from `low_score`), and synthetic/unverified withholding in [web/src/pages/Facts.jsx](../../web/src/pages/Facts.jsx), plus [tests/test_facts_provenance.py](../../tests/test_facts_provenance.py). Because local weights currently use `synthetic_v1` (`synthetic_only: true`) and `labelling/predictions/fact_scorer_v1.json` does not exist yet, UI scores are gated to pending/withheld until Sachi's real-data retrain & brain-mode run.

### Provisional Implementation Decisions (Awaiting Nikhil's Review)
- **Model provenance vs. evaluation gating in `GET /api/facts` & `Facts.jsx`:** Exposed read-only `"brain"` metadata alongside `"decisions"` in [web/api/server.py](../../web/api/server.py) keeping `provenance_valid` distinct from `evaluation_status` (`pending | passed | failed`) and `approved_as_default`, checking `docs/brain_results.md` for matching `Dataset ID` and verdict rather than auto-approving any real-data weights.
- **Predictions staleness & schema limitation:** Because `PredictionsFile` ([atlas/models.py](../../atlas/models.py)) lacks `dataset_id` and `trained_at` (or weights digest), `_predictions_match()` checks `model`, `threshold` (`<= 1e-4`), and dataset test item ID coverage; this cannot distinguish two consecutive retrains with identical threshold and test IDs. Recommended minimal schema improvement to Nikhil/Sachi: add optional `dataset_id` and `trained_at` fields to `PredictionsFile` and populate them in `atlas/brain/train.py`.
- **`Blocked` review validation & `run_id` 404 semantics:** `POST /api/blocked/review` validates `story_id` against `^[A-Za-z0-9._-]{1,80}$`, `status in {"correct", "wrong", "unsure"}`, and `1 <= len(by.strip()) <= 80` without requiring the story to already appear in an on-Volume `blocked/` report (reversible if strict existence check against `blocked/` is preferred). `GET /api/blocked/{run_id}` returns `404` when neither `blocked/<run_id>/` nor `output/poc_<run_id>.json` exists, and `200` with `companies: []` when an `output/poc_<run_id>.json` exists with no blocked reports.
- **Fact resolution (`facts_by_item`):** Resolved referenced `story.item_ids` cleanly from `output/poc_<run_id>.json` when present (since `BlockedReport` stores IDs rather than fact strings).
- **Non-clickable blocked original URL:** Displayed `<original_url> (not opened)` as non-linked monospace text rather than an anchor so users never accidentally open a blocked domain from the UI.

### Pending Dependencies on Teammates
- **Sachi (`S4`/`S7`/`S8`):** Run `python -m atlas.brain.train` on `labelling/dataset.json` (producing real-data `fact_scorer_v1.joblib`/`.json` and `labelling/predictions/fact_scorer_v1.json`), run `python -m atlas.brain.evaluate --predictions labelling/predictions/fact_scorer_v1.json --baseline tools/label/pool.js --dataset labelling/dataset.json --write-doc docs/brain_results.md`, and run `atlas.run` in `fact_brain = "brain"` mode to generate live `fact_candidates` / `fact_model` items.
- **Nikhil (`B` live run & `.env` Databricks auth):** Provide active Databricks credentials and Firecrawl key (where permitted), review provisional label adjudications in `labelling/final_labels/` (documented in [`provisional_labelling_decisions.md`](provisional_labelling_decisions.md)), and review optional `PredictionsFile` provenance fields (`dataset_id`, `trained_at`).
- **Ragini (`C` / search):** Confirm any Search client, credit ledger, or access-control decisions cleanly with `routes_search.py` and `FindSources.jsx` (note `routes_search.add` calls `find_sources.add_to_sources(cid, by)` without passing `_store()`, which is consistent with Databricks Volume storage in live use).

---

## 7. Next Stage Readiness & Instructions for Resuming `P7b` (Live QA)

- **P1–P6b implementation, offline test suites, and Vite production build (`npm run build`) are complete locally.**
- **Live E2E Verification (`P7b`):** Follow step-by-step checks in [`PARTH_STAGE4_LIVE_QA_CHECKLIST.md`](PARTH_STAGE4_LIVE_QA_CHECKLIST.md):
  1. Ensure `.env` has `ATLAS_PATH_PREFIX=dev/parth`, Databricks auth (`storage_check` -> `PASS`), and team-approved Firecrawl settings.
  2. Start the production app (`cd web; npm run build; npm start`) and walk through Blocked (`/blocked`), Facts (`/facts`), Find More Sources (`/find-sources`), and Full Brain Pipeline + Evaluator checks without unnecessary paid API calls.
