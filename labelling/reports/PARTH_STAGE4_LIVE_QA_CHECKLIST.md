# Parth Stage 4 Live QA Checklist (`Task P7`)

> **When to run:** Execute once `.env` holds valid Databricks credentials (`ATLAS_PATH_PREFIX=dev/parth`), Firecrawl key is active (where permitted), and Sachi has completed real-data retraining + brain-mode extraction. Never consume unnecessary paid API credits during QA—prefer saved search responses (`use_saved=True`) and `--no-search` / fixture checks wherever possible.

---

## Pre-Flight Check

1. Verify safe sandbox prefix in `.env`: `ATLAS_PATH_PREFIX=dev/parth`.
2. Run read/write storage sanity check:
   ```powershell
   .\.venv\Scripts\python.exe -m atlas.storage_check
   ```
   Expected: `PASS`.
3. Confirm production build is current (`cd web; npm run build`) and launch local app (`npm start` -> open printed `http://127.0.0.1:8765` URL and log in with printed password).

---

## 1. Blocked Flow (`/blocked`)

- [ ] Navigate to **Blocked** (`/blocked`) in the left sidebar (`Review` group).
- [ ] Verify initial empty state when the selected run has no `blocked/` files: displays `"No blocked-website coverage is stored for ... yet."` cleanly (zero uncaught console or API errors).
- [ ] Trigger or load a run containing `blocked/<run_id>/<company_id>.json` (e.g. Ingersoll Rand):
  - [ ] Latest run loads cleanly via `GET /api/blocked`.
  - [ ] Changing run in the topbar `RunPicker` loads that specific run via `GET /api/blocked/{run_id}` (and invalid/missing run ID returns clean error banner).
- [ ] Verify company header cards:
  - [ ] Displays `<company>`, `Blocked group`, `Searched` date, `Credits used`, and `notes`.
  - [ ] `<company>'s website blocked us: <url> not opened` appears as non-clickable text/badge — **confirm the blocked domain is NOT an `<a href>` clickable link**.
- [ ] Verify story cards:
  - [ ] Grade badge shows plain words: `"Official filing"`, `"Read from another website"`, or `"Headline only"`.
  - [ ] Short facts from `facts_by_item[id]` render cleanly when present.
  - [ ] `"Information gathered from:"` third-party `read === true` links open safely (`target="_blank" rel="noopener noreferrer"`).
  - [ ] `"Not read:"` reasons render in plain words (`robots.txt says no`, `its terms forbid automation`, `no terms page found`, `social media`, `error reading page`) with no fetched links.
- [ ] Verify review actions & persistence:
  - [ ] Clicking `Correct` / `Wrong` / `Unsure` without entering a name displays `"Enter your name first..."` error banner and makes no `POST`.
  - [ ] Enter reviewer name -> submit **Correct**, **Wrong**, and **Unsure** across stories -> verify `"Saved review (...)"` banner appears, `"checked by <name>"` renders on `Correct`, and hard page reload preserves reviews from `settings/blocked_reviews.json`.
  - [ ] Verify `"Show wrong stories (N)"` toggle hides `Wrong` stories by default and shows them cleanly when clicked (`0` visible shows calm hidden-stories empty state).

---

## 2. Facts Flow (`/facts`)

- [ ] Open **Facts** (`/facts`) with `fact_brain = "rules"` output:
  - [ ] Rules-mode items (`fact_model == null`) render identically to pre-Stage-4 layout (no score bars, no `"selected by a scoring model"` badge, no `"Show rejected candidates"` toggle).
  - [ ] Existing status counts, filter chips, `Important`/`Not important`/`Not decided` controls, and `"Save and rerun"` work identically.
- [ ] Verify synthetic-only / unavailable state (before Sachi's real-data retrain):
  - [ ] `GET /api/facts` returns `brain.provenance_valid: false`, `brain.evaluation_status: "pending"`, `brain.approved_as_default: false`.
  - [ ] Facts page shows honest pending/withheld banner (`"Model scores withheld: local weights (synthetic_v1) are synthetic-only..."`) and **never** renders synthetic scores as real-data model results.
- [ ] Verify real-data brain-mode output (after Sachi retrains on `ds_06c76e3c_fad46e45`, generates `labelling/predictions/fact_scorer_v1.json`, and updates `docs/brain_results.md`):
  - [ ] If evaluator passed (`evaluation_status: "passed"`): valid model scores (`ScoreBar` probability + `threshold`) and `"selected by a scoring model"` badge appear on `fact_model` items.
  - [ ] If evaluator failed (`evaluation_status: "failed"`): warning banner states model did not beat rules baseline and rules stay default (`approved_as_default: false`), rather than treating provenance validity as model approval.
  - [ ] Click `"Show rejected candidates"` toggle -> displays `kept === false` candidates cleanly:
    - [ ] Hard-rule rejections show `score 0.00` + `"Hard rule: ..."` wording.
    - [ ] Model-score rejections show probability `< threshold` + `"Model score below threshold"`.
    - [ ] Articles with zero rejected candidates display `"No rejected candidates for this article."`.

---

## 3. Find More Sources Flow (`/find-sources`)

- [ ] Open **Find more sources** (`/find-sources`).
- [ ] Verify `GET /api/search/credits` renders credit estimate (`10` credits for 5 queries) and remaining monthly credits without exposing any API key anywhere in DOM, network payload, or console logs.
- [ ] Verify disabled / missing-key guard states:
  - [ ] When `search_enabled = false` or `FIRECRAWL_API_KEY` is unset, the `"Find more sources"` button stays disabled with explanatory text (`"Searching is switched off in the settings."` / `"No search key is set yet..."`) and direct `POST /api/sources/find` returns `409`.
- [ ] Verify active shortlist & Add flow (using saved cached search results or permitted budget only):
  - [ ] Shortlist (`GET /api/sources/shortlist`) loads `tier` badge, `"Allows automated reading"`, URL, `why_wanted`, and `sample_headline` (or calm empty state when 0 pass vetting).
  - [ ] Enter reviewer name and click **Add** -> `POST /api/sources/add` succeeds idempotently and shows `"Added. Used from the next run."`.

---

## 4. Full Pipeline & Evaluation Verification (No Unnecessary Paid API Searches)

- [ ] Inspect run output envelope (`output/poc_<run_id>.json`) from a `fact_brain = "brain"` run (using offline/saved fixtures or permitted test run).
- [ ] Confirm `Item.fact_model == "fact_scorer_v1"` and `Item.fact_candidates` (`score`, `kept`, `reasons`, `text <= 200` chars with `<PERSON>` names scrubbed).
- [ ] Confirm `atlas/brain/weights/fact_scorer_v1.json` matches `labelling/dataset.json` (`dataset_id: "ds_06c76e3c_fad46e45"`, `synthetic_only: false`).
- [ ] Run evaluator & inspect [docs/brain_results.md](../../docs/brain_results.md):
  ```powershell
  .\.venv\Scripts\python.exe -m atlas.brain.evaluate `
    --predictions labelling/predictions/fact_scorer_v1.json `
    --baseline tools/label/pool.js `
    --dataset labelling/dataset.json `
    --write-doc docs/brain_results.md
  ```
- [ ] Confirm evaluation report shows side-by-side `rules_baseline` vs `fact_scorer_v1` precision, recall, 95% bootstrap CIs, `per_bad_reason`, `per_source`, `6 good vs 150 bad` warning, and exact Decision D10 verdict sentence.
- [ ] Confirm `Decision D1` cleanup reminder once Sachi finishes training: remove local laptop copies of pool/labels if required by final team sign-off.
