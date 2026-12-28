# Task 5 — Offline Compliance, File-Integrity & Handover Audit (`docs/v2/task5_audit.md`)

- **Audit Scope:** Final offline verification of Parth's V2 deliverables on `v2/parth-next` (audited from commit `18f0871`, based on `upstream/v2/integration` `ec3800c`)
- **Author / Auditor:** Parth
- **Date:** `2026-12-23`
- **Governing Contracts:** `00_PARENT.md` / `00_PARENT2.md` and `parth.md` / `parth2.md`
- **Live-Run Policy Observed:** Offline audit only; no live persistent Databricks runs attempted and no unexecuted live checks marked complete.

---

## 1. Repository Safety & Git Integrity

| Check | Verified Finding |
|---|---|
| Active branch & base | `v2/parth-next` branched from `upstream/v2/integration` (`ec3800c`). `4` commits ahead (`5ee492b`, `576704b`, `df9d2cb`, `18f0871`) and `0` behind `ec3800c` prior to Task 5 commit. Matches `origin/v2/parth-next` (`0 / 0`). |
| Remote state (`upstream`) | `upstream/v2/integration` remains at `ec3800c` (`0` ahead, `5` behind `upstream/main` `001184a`). `upstream/v2/ragini-nikhil-next` sits at `51cdde9`. No new commits appeared on `upstream` since Task 4. |
| Ownership boundary (`git diff --name-only ec3800c..HEAD`) | Only Parth-owned files modified/added (`config/v2/trl.yaml`, `config/v2/profile.yaml`, `tests/test_v2_flow.py`, `docs/v2/trl_check.md`, `docs/v2/profile_notes.md`, `docs/v2/test_plan.md`, `docs/v2/test_results.md`, plus Task 5 `parth_handoff.md` & `task5_audit.md`). **Zero teammate-owned files modified.** |
| Commit attribution & `.env` | All commits authored by `Parth Sardeshmukh <parthsardeshmukh26@gmail.com>` with zero `Co-Authored-By` lines. `git ls-files .env` is empty (`.env` stays untracked and git-ignored). |
| Five untracked Stage 4 files | Preserved completely intact: `labelling/labels/labels_parth_revised.json`, `labelling/reports/disagreement_audit.md`, `labelling/reports/final_four_person_adjudication.md`, `labelling/reports/parth_label_correction_report.md`, `labelling/reports/team_adjudication.md`. |

---

## 2. Files Inspected & Deliverable Audit Findings

### Parth Deliverables Audited
1. **`config/v2/trl.yaml` (verified):**
   - `assess.load_trl_rules()` parses all 9 levels (`1..9` without gaps or duplicates).
   - Every level explicitly defines `negative_keywords`, `min_sources` (`1` for L1–L6; `2` for L7–L9), and `needs_independent_source` (`false` for L1–L6; `true` for L7–L9).
   - Manual examples remain unaltered (`Carnot Compression`: 6, `REJOOL GmbH`: 7, `Hydrostor`: 9). Independent-source gates on L7–L9 were **not** weakened to force agreement.
2. **`docs/v2/trl_check.md` (verified):**
   - Accurately records `score_trl` results against `config/v2/trl.yaml`: `Carnot = 6` (match), `REJOOL = None` (7 with 1 independent source), `Hydrostor = None` (9 with 1 independent source), explaining why own-site-only claims safely return `None`.
3. **`config/v2/profile.yaml` & `docs/v2/profile_notes.md` (verified):**
   - `load_profile()` resolves: `CP1..CP4 = "on"`, `auto_confidence = "high"` (`0.85 >= 0.8`), `max_reruns = 3`, `reminder_hours = 12.0`, `search_calls_per_job = 5`, `channels = {'stored_items': True, 'own_site': True, 'sec_edgar': True, 'news_mentions': True, 'search': False}`.
   - Prohibited channels (`linkedin`, `blocked_domains`, `login_or_paywall`, `paid_databases`) stay `enabled: false`, `prohibited: true`, `locked_off: true` and are excluded from `Profile.channels`.
   - `docs/v2/profile_notes.md` cleanly distinguishes loader-consumed keys, code-hardcoded invariants, and ignored YAML keys (`trade_rss_feeds`, `max_total_reruns_per_job`, `max_results_per_search_call`, etc.).
4. **`tests/test_v2_flow.py` (verified):**
   - 15 executable integration tests (`test_01`..`test_12`, splitting CP1–CP4 step-only rejection checks cleanly into `test_02a`..`test_02d`) using real `Engine`, `JobStore(MemoryBackend())`, `Registry(MemoryBackend())`, `planner`, `extract`, `review`, `assess`, and `report`, with only research faked and `socket.socket` disabled (`no_network`).
   - Covers all 11 required scenarios plus compliance/blocked-site isolation.
5. **`docs/v2/test_plan.md` & `docs/v2/test_results.md` (verified):**
   - All 41 fixed V2 `field_id`s mapped across 5 compliant test startups (`Storelectric`, `HyET Hydrogen`, `GRZ Technologies`, `SKYRE`, `POLASTECH`).
   - Checklists cleanly separate offline test verification (`[x]` on bug routing / `[ ] PENDING LIVE RUN` on live workflow/Databricks/UI items). Zero live results or source links invented.
6. **`docs/v2/parth_handoff.md` (updated in Task 5):**
   - Refreshed from the pre-integration `2026-12-17` snapshot so teammates no longer read outdated claims that `atlas/v2/` is missing or `tests/test_v2_flow.py` is deferred.

---

## 3. Privacy & Compliance Audit Findings (Code, Config, Tests & Docs)

| Compliance Requirement | Status | Exact File & Line Evidence |
|---|---|---|
| **No raw page text persisted** | **Pass (Verified)** | `Document.text = Field(default="", exclude=True)` (`atlas/v2/models.py:50`). `JobStore.save()` calls `job.model_dump(mode="json")` (`atlas/v2/store.py:66`). Verified in `tests/test_v2_flow.py:217-218` (`all("text" not in doc for doc in saved_json["documents"])`). Note: live Databricks JSON inspection awaits `DATABRICKS_TOKEN`. |
| **Quotes <= 200 chars & word-for-word** | **Pass (Verified)** | `QUOTE_MAX = 200` with `DataPoint._short_quote` (`atlas/v2/models.py:29, 64-67`); `cut_quote` and `quote_found` (`atlas/v2/extract.py:26, 70-92`). Verified across extracted points in `tests/test_v2_flow.py:213-215`. |
| **No PII stored/extracted; `ceo` & `contact` = `"to complete"`** | **Pass (Verified)** | `fields.py:113, 165-166, 171` marks `ceo` & `contact` `personal=True` (`PERSONAL_FIELD_IDS`); `planner.py:201` omits personal fields; `extract.py:176, 183, 210-213` drops any quote modified by `atlas.extract.scrub` (`contains_personal_data`); `report.py:114-115` forces `if f.personal: values[f.field_id] = F.TO_COMPLETE`. Verified in `tests/test_v2_flow.py:205-206, 216`. |
| **Blocked, login/paywall, LinkedIn & paid DBs never accessed** | **Pass (Verified)** | `config/v2/profile.yaml:125-144` locks `linkedin`, `blocked_domains`, `login_or_paywall`, `paid_databases` off; `planner.py:29` defines `NEVER_CHANNELS = ("linkedin",)`; `research.py:5-7, 44, 104` and `reader.py:42-66, 71, 81` enforce `ComplianceGate` & `Registry` blocking; `review.py:74-76` drops blocked points. Programmatic regex scan confirmed zero `linkedin.com`, `cagi.org`, `prnewswire.com`, `businesswire.com`, `irco.com`, `sundyne.com`, `lontra.co.uk` links in `config/v2/`, `docs/v2/`, `atlas/v2/`, or `tests/test_v2_flow.py`. |
| **CP4 cannot be disabled or auto-approved** | **Pass (Verified)** | `atlas/v2/profile.py:39-40, 56` ignores CP4 overrides and hardcodes `mode("CP4") == "on"`; `atlas/v2/engine.py:160-163` never auto-passes `"on"`. Verified in `tests/test_v2_flow.py:459-481` (`test_09`). |
| **Timeout never auto-approves** | **Pass (Verified)** | `atlas/v2/batch.py:66-75` (`overdue`) only filters waiting jobs (`waited >= 12h`); never mutates `Job.status` or calls `decide`. Verified in `tests/test_v2_flow.py:497-519` (`test_11`). |
| **Rejection requires feedback & enforces step-only rerun limit** | **Pass (Verified)** | `atlas/v2/engine.py:202-221` raises `EngineError` on empty feedback, enforces `job.iterations[phase] >= max_reruns` (`3`), and reruns only the rejected step (or `edits["rerun"]` at CP4). Verified in `tests/test_v2_flow.py:227-311` (`test_02a`..`test_03`). |
| **No AI model called** | **Pass (Verified)** | `atlas/v2/llm.py:19-49` allows only `PROVIDERS = ("placeholder",)` and raises `ProviderNotApproved` otherwise. Verified in `tests/test_v2_flow.py:220` and `tests/test_v2_llm.py`. |
| **No secrets/credentials committed** | **Pass (Verified)** | Regex scan (`dapi...`, `fc-...`, `hf_...`, `sk-...`) returned 0 hits in `config/v2/`, `docs/v2/`, `atlas/v2/`, and `tests/test_v2_flow.py`. `.env` is untracked (`git ls-files .env` empty). |

**Non-critical compliance/design observation (low risk, documented for Ragini):**
- In `atlas/v2/profile.py:39-40`, `_modes` skips validation on `k == "CP4"` before `Profile.mode("CP4")` returns `"on"`. Thus `CP4: "invalid_string"` does not raise `ValueError` at config load (though it still resolves safely to `"on"` at runtime). Already logged for Ragini in `docs/v2/profile_notes.md` §4.

---

## 4. Verification Commands & Test Results

- **Programmatic deliverable & secret audit (`config/v2`, `docs/v2`, `atlas/v2`, `tests/test_v2_flow.py`):**
  - `TRL audit OK: [('Carnot Compression', 6, 6), ('REJOOL GmbH', 7, None), ('Hydrostor', 9, None)]`
  - `Profile audit OK`
  - `Secret & prohibited URL scan OK`
- **Targeted V2 test suites (`tests/test_v2_flow.py`, `test_v2_assess.py`, `test_v2_profile.py`, `test_v2_engine.py`, `test_v2_review.py`, `test_v2_registry.py`, `test_v2_report.py`, `test_v2_llm.py`, `test_v2_models_store.py`):**
  - **70 passed in 9.94s** (0 failed, 0 skipped)
- **Full suite comparison vs Task 4 baseline (`912 passed, 1 skipped, 1 warning`):**
  - Re-run after final Task 5 edits (`docs/v2/task5_audit.md`, `docs/v2/parth_handoff.md`): see Section 6 output in final report (no code files modified; expected identical `912 passed, 1 skipped, 1 warning`, where `1 skipped` = V1 `tests/test_brain_embed.py` requiring `RUN_MODEL_TESTS=1` and `1 warning` = V1 `test_brain_api.py` hashing embedder `UserWarning`).

---

## 5. Offline Verification vs Live Validation Separation

- **Completed Offline (Verified by Execution):**
  - TRL YAML schema loading (`load_trl_rules`), keyword/negative-keyword/source-count scoring (`score_trl`), and manual example bounds.
  - Profile YAML adapter (`load_profile` / `_flatten`), mandatory `CP4` lock, disabled prohibited channels, `12`h reminder config.
  - Full 15-test offline V2 workflow integration (`tests/test_v2_flow.py`) across real `Engine`, `MemoryBackend`, `planner`, `extract`, `assess`, `review`, `report` (`pdf`, `pptx`, `docx`).
  - `ComplianceGate` unit tests & live `robots.txt` pre-check (`2026-12-17`, HTTP 200 `allowed: True`) for all 8 public benchmark startup websites.
- **Pending Live Validation (Blocked — Not Executed):**
  - Live Databricks persistence (`VolumeBackend` `v2/jobs/<job_id>.json`, `v2/registry.json`, `v2/reports/<job_id>/`).
  - Live 5-startup end-to-end runs through `Final_UI` (`http://localhost:5180/startups`) + API (`port 8790`).
  - Real-page extraction evaluation against the `>= 15 of 41` fields Done gate (`00_PARENT2.md` §8) and eye-inspection of a real saved Databricks job JSON file.

---

## 6. Outstanding Blockers & Responsible Owners

| Blocker / Open Question | Owner | Current Status | Required Action Before Live 5-Startup Run |
|---|---|---|---|
| **Missing `DATABRICKS_TOKEN` in `.env`** | **Nikhil** (Ops / Env) | **Blocking** (`token_set: False`; `databricks_host_set: True`, `prefix: 'dev/parth'`) | Provide valid Databricks token locally in `.env` (never commit) so `VolumeBackend` & `research._scout()` can read/write. |
| **`upstream/main` (`001184a`) 25-field `extract_rules.py` not in `v2/integration` (`ec3800c`)** | **Sachi / Nikhil / Ragini** | **Blocking quality gate** (`0` ahead, `5` behind on `v2/integration`; `ec3800c:extract.py` has 6 fields + `LOCATION` `"an"` bug) | Merge/fast-forward `upstream/main` (`001184a`) + `v2/ragini-nikhil-next` (`51cdde9`) into `v2/integration` (or rebase after PR #15 review). |
| **Sachi's real 5-startup run status** | **Sachi** | **0 of 5 real startups run** (only 5 invented sample fixtures run on `001184a` per `docs/v2/extraction_results.md`) | Confirm whether Sachi will run any startups first or if Parth runs all 5 once `DATABRICKS_TOKEN` & `extract_rules.py` are ready. |
| **`Final_UI` dependencies & build status** | **Ragini / Parth** | **`Final_UI/node_modules: False`, `Final_UI/dist: False`** (V1 `web/` builds, `Final_UI/` not installed locally yet) | Run `cd Final_UI && npm ci && npm run build` and start `npm run dev` (`http://localhost:5180/startups`) prior to live UI QA. |
| **Profile mapping questions** (`docs/v2/profile_notes.md` §4) | **Ragini** | **Open for review** (`trade_rss_feeds` omitted in `_flatten()`, hardcoded `MAX_DOCS=10` / `limit=5`, `CP4` invalid-mode check, `reviewers`/`max_total_reruns_per_job`) | Review `docs/v2/profile_notes.md` and confirm whether `_flatten()` / `reader.py` / `research.py` should align with YAML keys. |
| **TRL manual-example independent source questions** (`docs/v2/trl_check.md`) | **Sachi** | **Open for review** (`REJOOL` and `Hydrostor` give `None` on own-site-only claims under `min_sources=2`, `needs_independent_source=true`) | Confirm keeping strict L7–L9 independent-source gate (recommended) and adding 1 independent URL per L7–L9 manual example if unit parity is wanted. |

---

## 7. Recommended Next Actions

1. **Team PR & Branch Sync:** Review/merge Parth's `v2/parth-next` PR (#15) and reconcile `v2/integration` (`ec3800c`) with `upstream/main` (`001184a`) and `v2/ragini-nikhil-next` (`51cdde9`) so the 25-field `extract_rules.py`, parallel `reader.py`, and logo/UI updates are all together.
2. **Environment Prep:** Add `DATABRICKS_TOKEN` to local `.env` (keeping `ATLAS_PATH_PREFIX=dev/parth`) and run `cd Final_UI && npm ci && npm run build`.
3. **Execute Live 5-Startup Run (Completion of Task 4 & Task 6):** Run `Storelectric`, `HyET Hydrogen`, `GRZ Technologies`, `SKYRE`, and `POLASTECH` through `Final_UI` (`CP1`–`CP4`), populate `docs/v2/test_results.md`, eye-inspect a saved Databricks `v2/jobs/<job_id>.json`, and finish Checklist 3.1–3.8 accuracy comparison.
