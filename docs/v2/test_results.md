# Version 2 Five-Startup Live Validation Results (`docs/v2/test_results.md`)

- **Owner / Lead:** Parth
- **Branch & Commit:** `v2/parth-next` at `df9d2cb` (based on `upstream/v2/integration` `ec3800c`)
- **Date:** `2026-12-23`
- **Status:** **BLOCKED BEFORE LIVE EXECUTION — NO LIVE RUNS PERFORMED**

> **Stop-condition notice (`Task 4 §3 & §8`):** Live persistent runs against Databricks (`VolumeBackend`) and `research._scout()` could **not** execute because `DATABRICKS_TOKEN` is unset in `.env`. Per instructions, `MemoryBackend()` was **not** substituted as a Databricks validation, and zero run metrics or outputs have been fabricated.

---

## 1. Pre-Run Environment, Branch & Sachi Coordination Audit

### 1.1 Active Codebase vs `upstream/main` Discrepancy
- `v2/parth-next` (`df9d2cb`) is based on `upstream/v2/integration` (`ec3800c`), which still contains the older **6-field** extractor (`atlas/v2/extract.py`: `location`, `founded`, `company_type`, `employees`, `patent_count`, `website`) and sequential `reader.py`.
- Meanwhile, `upstream/main` (`001184a`) already contains:
  - PR #13 (`95b91a9`: Ragini + Nikhil next-stage parallel `reader.py`, notices, `docs/v2/how_to_run.md`, `docs/v2/data_model.md`).
  - Sachi's newer **25-field** extraction PR/commits (`e56920b`, `02aa772`, `001184a`: `atlas/v2/extract_rules.py`, updated `assess.py` `"Draft:"` formatting, updated `review.py`/`report.py`, `tools/v2_extract_run.py`, and `docs/v2/extraction_results.md`).
- **Sachi's current startup run status (verified from `upstream/main:docs/v2/extraction_results.md`):**
  - Sachi has **not** run any of the five real `test_plan.md` startups (`Storelectric`, `HyET Hydrogen`, `GRZ Technologies`, `SKYRE`, `POLASTECH`) because her workspace could not access external websites.
  - Sachi ran only five offline invented sample-text fixtures (`Kelvora Compression B.V.` 22/41, `Brinecell Energy Ltd` 12/41, `Vaporsorb Systems K.K.` 16/41, `Hydrion Separations Inc.` 18/41, `Metahyd GmbH` 13/41).
  - Therefore, **0 of 5** live startups have results from Sachi or Parth.

### 1.2 Live-Run Prerequisites Check (`2026-12-23`)

| Prerequisite | Status | Verified Details |
|---|---|---|
| Databricks Host (`DATABRICKS_HOST`) | **Present** | Configured in `.env` (non-empty). |
| Databricks Token (`DATABRICKS_TOKEN`) | **MISSING (HARD BLOCKER)** | Empty/unset in `.env` (`bool == False`). Blocks `VolumeBackend()`, `Registry(VolumeBackend())`, and `research._scout()` (`atlas.storage.list_dir("output")`, `review.load_fact_decisions()`). |
| Isolated Volume Prefix (`ATLAS_PATH_PREFIX`) | **Present** | `'dev/parth'` (Parth-isolated prefix). |
| Contact Email (`CONTACT_EMAIL`) | **Present** | Configured in `.env` (`ComplianceGate` User-Agent ready). |
| Firecrawl Search Key (`FIRECRAWL_API_KEY`) | **Unset** | Empty in `.env` (`web_search: false` in `config/v2/profile.yaml`, so web search stays disabled). |
| Export Dependencies (`python-pptx`, `reportlab`, `python-docx`) | **Installed** | All 3 present in `.venv` (`python-docx==1.2.0` installed). |
| API Server (`starlette`, `uvicorn`) | **Installed** | Present in `.venv`. |
| Frontend (`Final_UI/node_modules`) | **Not installed** | `Final_UI/` exists on `ec3800c`, but `npm ci` has not been run yet (`Final_UI/node_modules` missing). |
| Active Extractor (`ec3800c` vs `001184a`) | **Outdated on `ec3800c`** | `extract_rules.py` (25 fields) and `tools/v2_extract_run.py` are on `upstream/main` (`001184a`), not yet merged into `v2/integration` (`ec3800c`). |

---

## 2. Five-Startup Run Results Table

| startup | pages read | data points | fields filled of 41 | TRL | wrong values found by hand | notices (blocked / slow) | time |
|---|---:|---:|---:|---|---|---|---|
| **Storelectric Ltd.** (`https://storelectric.com/`) | Not run (blocked) | — | — / 41 | — | — | Not executed: missing `DATABRICKS_TOKEN` (& `001184a` not on `ec3800c`) | — |
| **HyET Hydrogen B.V.** (`https://hyethydrogen.com/`) | Not run (blocked) | — | — / 41 | — | — | Not executed: missing `DATABRICKS_TOKEN` (& `001184a` not on `ec3800c`) | — |
| **GRZ Technologies SA** (`https://www.grz-technologies.com/`) | Not run (blocked) | — | — / 41 | — | — | Not executed: missing `DATABRICKS_TOKEN` (& `001184a` not on `ec3800c`) | — |
| **SKYRE, Inc.** (`https://www.skyre-inc.com/`) | Not run (blocked) | — | — / 41 | — | — | Not executed: missing `DATABRICKS_TOKEN` (& `001184a` not on `ec3800c`) | — |
| **POLASTECH Inc.** (`https://polastech.co.jp/en/`) | Not run (blocked) | — | — / 41 | — | — | Not executed: missing `DATABRICKS_TOKEN` (& `001184a` not on `ec3800c`) | — |

### 2.1 Per-Startup Pre-Run Field & Readiness Notes (From `docs/v2/test_plan.md`)

For every startup, the manual baseline in `docs/v2/test_plan.md` already separates fields into four categories (no values fabricated):

1. **Storelectric Ltd. (`https://storelectric.com/`)**
   - **Source / Date of Run:** Not run yet (`0` Parth live runs, `0` Sachi live runs).
   - **Intentionally `"to complete"` (policy / CP3):** `ceo`, `contact`, `ip_people` (Rule 3 PII lock); plus all 12 CP3 Assessment/Value fields until Reviewer input.
   - **Unavailable on checked public pages (`test_plan.md`):** `founded`, `employees`, `revenue`, `investment`, `investors`, `customers`, `product_cost`, `running_cost`, `efficiency`, `lifetime`, `maintenance`, exact `patent_count`.
   - **Pending automated extraction (once unblocked):** `location`, `company_type`, `investment_phase`, `products_in_operation`, `looking_for`, `main_product`, `other_products`, `target_market`, `production_capacity`, `operating_principle`, `materials`, `operating_conditions`, `website`, `attachments` (note: on `ec3800c` without `001184a`, only 6 fields can extract).
   - **Checkpoints / Exports:** Pending live run.

2. **HyET Hydrogen B.V. (`https://hyethydrogen.com/`)**
   - **Source / Date of Run:** Not run yet (`0` Parth live runs, `0` Sachi live runs).
   - **Intentionally `"to complete"`:** `ceo`, `contact`, `ip_people`, plus 12 CP3 Assessment/Value fields.
   - **Unavailable on checked public pages:** `founded`, `employees`, `revenue`, `investment`, `investors` (exact shareholders), `patent_count`, `product_cost`, `running_cost`, `production_capacity`, `efficiency`, `lifetime`.
   - **Pending automated extraction:** `location`, `company_type`, `investment_phase`, `products_in_operation`, `looking_for`, `main_product`, `other_products`, `target_market`, `customers`, `operating_principle`, `materials`, `operating_conditions`, `maintenance`, `website`, `attachments`.
   - **Checkpoints / Exports:** Pending live run.

3. **GRZ Technologies SA (`https://www.grz-technologies.com/`)**
   - **Source / Date of Run:** Not run yet (`0` Parth live runs, `0` Sachi live runs).
   - **Intentionally `"to complete"`:** `ceo`, `contact`, `ip_people`, plus 12 CP3 Assessment/Value fields.
   - **Unavailable on checked public pages:** `founded` (exact year omitted in checked snippet), `employees`, `revenue`, `investment`, `investors` (named list), `patent_count`, `customers` (pending `/case-studies/`), `product_cost`, `production_capacity`, `lifetime`.
   - **Pending automated extraction:** `location`, `company_type`, `investment_phase`, `products_in_operation`, `looking_for`, `main_product`, `other_products`, `target_market`, `running_cost`, `operating_principle`, `efficiency`, `materials`, `operating_conditions`, `maintenance`, `website`, `attachments`.
   - **Checkpoints / Exports:** Pending live run.

4. **SKYRE, Inc. (`https://www.skyre-inc.com/`)**
   - **Source / Date of Run:** Not run yet (`0` Parth live runs, `0` Sachi live runs).
   - **Intentionally `"to complete"`:** `ceo`, `contact`, `ip_people`, plus 12 CP3 Assessment/Value fields.
   - **Unavailable on checked public pages:** `employees`, `investment`, `investors`, `customers` (unnamed commercial buyers), `product_cost`, `running_cost`, `lifetime`.
   - **Pending automated extraction:** `location`, `founded`, `company_type`, `revenue` (`$8.5 million` newly signed contracts), `investment_phase`, `products_in_operation`, `looking_for`, `patent_count` (`43`), `main_product`, `other_products`, `target_market`, `production_capacity`, `operating_principle`, `efficiency`, `materials`, `operating_conditions`, `maintenance`, `website`, `attachments`.
   - **Checkpoints / Exports:** Pending live run.

5. **POLASTECH Inc. (`https://polastech.co.jp/en/`)**
   - **Source / Date of Run:** Not run yet (`0` Parth live runs, `0` Sachi live runs).
   - **Intentionally `"to complete"`:** `ceo`, `contact`, `ip_people`, plus 12 CP3 Assessment/Value fields.
   - **Unavailable on checked public pages:** `employees`, `revenue`, `investment` (exact sum), `investors` (primary page unparsed), `patent_count`, `product_cost`, `running_cost`, `efficiency`, `maintenance`.
   - **Pending automated extraction:** `location`, `founded`, `company_type`, `investment_phase`, `products_in_operation`, `looking_for`, `main_product`, `other_products`, `target_market`, `customers` (legacy 2015 Mitsubishi Chemical plant reference), `production_capacity`, `operating_principle`, `materials`, `operating_conditions`, `lifetime`, `website`, `attachments`.
   - **Checkpoints / Exports:** Pending live run.

---

## 3. Eight Verification Checklists Summary

*(Full per-item checkboxes and exact offline vs live status are recorded in `docs/v2/test_plan.md` §3.)*

| Checklist | Live Run Status | Offline Verification Evidence |
|---|---|---|
| 3.1 Checkpoint 1 (`AWAITING_CP1`) | **Pending live run** | Offline verified in `tests/test_v2_flow.py` (`test_01`, `test_02a`, `test_04`) using real `Engine` + `planner.plan`. |
| 3.2 Checkpoint 2 (`AWAITING_CP2`) | **Pending live run** | Offline verified: `Document.text` omitted in `MemoryBackend` JSON (`test_01`), quotes `<= 200` chars & word-for-word, zero AI (`llm.is_placeholder()`), CP2 rerun scope (`test_02b`). Live `ComplianceGate` fetches pending. |
| 3.3 Checkpoint 3 (`AWAITING_CP3`) | **Pending live run** | Offline verified: TRL `6` from real `extract` (`test_01`), `score_trl` rules (`docs/v2/trl_check.md`), conflict marking & site blocking (`test_06`, `test_07`), CP3 rerun scope (`test_02c`). |
| 3.4 Checkpoint 4 (`AWAITING_APPROVAL`) | **Pending live run** | Offline verified: `CP4` mandatory lock (`test_09`), `ceo`/`contact`/`revenue` `"to complete"` (`test_01`), CP4 rerun (`test_02d`), Reviewer gate (`test_10`), `DONE` + `export`. |
| 3.5 Final Report | **Pending live run** | Offline verified: `pdf`, `pptx`, `docx` export bytes non-empty (`test_01`, `tests/test_v2_report.py` 13 passed). Databricks Volume `v2/reports/<job_id>/` storage **unverified** without token. |
| 3.6 Source Compliance | **Pending live run** | Offline verified: blocked/refused URLs excluded in `test_12_blocked_and_refused_sites_never_enter_documents_or_points`; live `robots.txt` check on 5 startup domains ran HTTP 200 (`allowed: True`) on `2026-12-17`. |
| 3.7 Missing Data | **Pending live run** | Offline verified in `test_01` and `test_12`: `ceo`, `contact`, and unsourced fields print `"to complete"`. |
| 3.8 Accuracy Comparison (vs 5 Startups) | **Blocked (Not Started)** | Cannot score 5 live reports against `docs/v2/test_plan.md` §2 until `DATABRICKS_TOKEN` is configured and `upstream/main` (`001184a`) 25-field extractor is merged into `v2/integration`. |

---

## 4. Bugs, Gaps & Blockers Routed to Owners

| ID | Owner | Area / Module | Description, Reproduction & Evidence |
|---|---|---|---|
| `B-01` | **Nikhil** (Env / Ops) | Databricks Volume Auth (`atlas/v2/store.py`, `atlas/storage.py`) | **Blocker:** `DATABRICKS_TOKEN` is unset in `.env`. Repro: call `VolumeBackend()` or `research._scout()` -> fails auth. Blocks Task 4 live persistence & Task 5 saved-job file inspection. |
| `B-02` | **Sachi** | `atlas/v2/extract.py:50` (`LOCATION` regex on `ec3800c`) | **Defect on `ec3800c`:** Repro: extract `"NordicAir Compressors AB is headquartered in Gothenburg, Sweden and holds 12 granted patents."` Expected: `"Gothenburg, Sweden"`. Actual on `ec3800c`: `"Gothenburg, Sweden an"` because `an` inside `LOCATION` lacks word boundaries. Fixed in `upstream/main` (`001184a` `extract_rules.py`), needs merge into `v2/integration`. |
| `B-03` | **Sachi** | `atlas/v2/extract.py` (6-field vs 25-field coverage) | **Integration Gap:** `v2/integration` (`ec3800c`) still carries only 6 extracted fields (`RULE_FIELDS` + `website`), whereas `00_PARENT2.md` §8 Done Gate requires `>= 15 of 41` fields filled. Requires merging Sachi's `001184a` (`extract_rules.py`) into `v2/integration` before the 5-startup live run. |
| `B-04` | **Ragini** | `v2/integration` (`ec3800c`) vs `upstream/main` (`001184a`) & `v2/ragini-nikhil-next` (`51cdde9`) | **Branch Sync Gap:** `v2/integration` (`ec3800c`) lacks PR #13 (`95b91a9`: parallel `reader.py`, notices, `how_to_run.md`) and `51cdde9` UI updates. Also `Final_UI/node_modules` requires `npm ci` once synced. |
| `B-05` | **Ragini** | `atlas/v2/profile.py:89`, `reader.py:19-20`, `research.py:59` | **Profile Mapping Gaps (from Task 2):** `_flatten()` omits `channels.trade_rss_feeds` (hardcoding `stored_items=True`); `reader.py` hardcodes `MAX_DOCS=10` and `research._search` hardcodes `limit=5` rather than reading `config/v2/profile.yaml`. |
