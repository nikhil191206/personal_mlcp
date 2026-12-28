# Scouting Profile Configuration Notes (`docs/v2/profile_notes.md`)

- **Owner:** Parth
- **Verified Against:** `atlas/v2/profile.py`, `atlas/v2/engine.py`, `atlas/v2/research.py`, `atlas/v2/reader.py`, `atlas/v2/registry.py`, `atlas/v2/batch.py`, `atlas/v2/models.py`, `atlas/v2/llm.py`, `atlas/v2/extract.py`, `atlas/v2/report.py` on branch `v2/parth-next` (`ec3800c`)
- **Authoritative Agreement:** `00_PARENT2.md` & `parth2.md`
- **Date:** `2026-12-22`

---

## 1. Profile Answers to Previous Questions

Ragini implemented `atlas/v2/profile.py` with a grouped-to-flat adapter (`_flatten()`, triggered whenever `"schema_version" in data` at `atlas/v2/profile.py:64-95`), settling the five earlier questions:

1. **Startup loading vs per-job overrides:** `Engine.__init__` calls `load_profile()` once (`atlas/v2/engine.py:42`) when no `Profile` is passed; `Job` does not store a per-job profile override.
2. **Flat vs grouped YAML keys:** `profile.py` keeps flat Pydantic fields on `Profile` and uses `_flatten(d)` to read Parth's grouped `config/v2/profile.yaml`. *(Important: `schema_version` must remain present in `profile.yaml`, otherwise `load_profile` skips `_flatten()` and silently falls back to Pydantic defaults because unknown top-level grouped keys would be ignored.)*
3. **Confidence threshold mapping:** Numeric `auto_approve.confidence_threshold` is mapped by `_flatten()` (`profile.py:78-79`) via `>= 0.8 -> "high"` else `"medium"`. With `0.85` in `profile.yaml`, `Profile.auto_confidence` resolves to `"high"`.
4. **Channel name mapping:** `profile.py:89-93` and `research.py:67-68` translate:
   - `company_website` -> `own_site`
   - `sec_edgar` -> `sec_edgar`
   - `gdelt` -> `news_mentions`
   - `web_search` -> `search`
   - *(Gap: `trade_rss_feeds` is mapped in `research.PLAN_NAMES` to `"stored_items"`, but `_flatten()` in `profile.py:89` omits `trade_rss_feeds` and hardcodes `stored_items: True`.)*
5. **Rerun scope:** `Engine.decide` enforces `self.profile.max_reruns` (`3`) **per phase** (`job.iterations.get(phase, 0) >= self.profile.max_reruns`, `engine.py:209-212`), not across the whole job.
6. **Reminder timing (`24` -> `12` hours):** Confirmed at `12` hours (`config/v2/profile.yaml:89`), matching `00_PARENT2.md` §5 (*"Reminder after 12 hours"*), `Profile.reminder_hours: float = 12` (`profile.py:20`), and `batch.overdue(hours=12)` (`batch.py:66`).

---

## 2. Configuration Mapping & Enforcement Table

| `config/v2/profile.yaml` Key | YAML Value | Enforcement Category | Actual Code Location & Behavior |
|---|---|---|---|
| `schema_version` | `"1.0"` | **Consumed by `profile.py`** | `profile.py:64` — presence triggers `_flatten(data)`. |
| `checkpoints.CP1..CP3.mode` | `"on"` | **Consumed by `profile.py`** | `profile.py:72-77, 34-46` — extracted per CP, validated against `("on", "auto", "off")`; `Engine._auto_passes` (`engine.py:160-170`) checks mode. |
| `checkpoints.CP4.mode` | `"on"` | **Enforced in `profile.py` & `engine.py`** | `profile.py:39-40, 56` — `_modes` skips `"CP4"` and `Profile.mode("CP4")` always returns `"on"`. Cannot be disabled or set to `"auto"`. |
| `auto_approve.enabled` | `false` | **Consumed by `profile.py`** | `profile.py:75-76` — while `false`, forces `"auto"` on CP1–CP3 to `"on"`. |
| `auto_approve.confidence_threshold` | `0.85` | **Consumed by `profile.py` & `engine.py`** | `profile.py:78-79` -> `Profile.auto_confidence = "high"` (`>= 0.8` else `"medium"`); checked in `engine.py:169-170`. |
| `auto_approve.require_zero_conflicts` | `true` | **Enforced in code (hardcoded)** | `engine.py:170` (`and not p.conflict`) enforces zero conflicts for auto-approve regardless of YAML flag. |
| `auto_approve.require_no_blocked_domains` | `true` | **Enforced in code (hardcoded)** | `research.py:104`, `reader.py:71, 81`, `review.py:74-76` drop/skip blocked domains before `assess`/auto-approve. |
| `auto_approve.min_independent_sources` | `2` | **Ignored** | Not read by `profile.py` or `engine.py`; not checked by `_auto_passes`. *(TRL L7–9 independently enforces `min_sources: 2` in `assess.py`, not auto-approve.)* |
| `auto_approve.require_all_personal_fields_omitted`, `applies_to`, `excluded_checkpoints` | `true` / lists | **Ignored / hardcoded elsewhere** | Not read from YAML; personal fields omitted globally in `extract`/`report`, `CP4` excluded in `Profile.mode()`. |
| `reruns.max_reruns_per_checkpoint` | `3` | **Consumed by `profile.py` & `engine.py`** | `profile.py:80-82` -> `Profile.max_reruns = 3`; enforced per phase in `engine.py:209-212`. |
| `reruns.max_total_reruns_per_job` | `6` | **Ignored** | Not read by `profile.py`; `Engine.decide` checks per-phase `job.iterations[phase]` only. |
| `reruns.per_checkpoint`, `on_limit_reached` | `{3}` / string | **Ignored / hardcoded** | Not read by `profile.py`; `Engine.decide` raises `EngineError` at limit (`engine.py:210-212`). |
| `reruns.scope_on_reject`, `require_feedback_on_reject` | `"step_only"` / `true` | **Enforced in code (hardcoded)** | `engine.py:139, 203-220` — reject always requires non-empty `feedback` and reruns only the rejected phase (or `CP4`'s `edits["rerun"]` subset). |
| `reminders.initial_after_hours` | `12` | **Consumed by `profile.py` & `engine.py`** | `profile.py:83-85` -> `Profile.reminder_hours = 12`; `engine.py:68-69` calls `batch.overdue(..., hours=12)`. |
| `reminders.enabled`, `repeat_every_hours`, `max_reminders`, `escalate_after_hours` | `true` / `24` / `3` / `72` | **Ignored** | Not read by `profile.py` or `batch.overdue`; `overdue` is a pure single-cutoff filter (`waited >= hours`). |
| `search.max_search_calls_per_job` | `5` | **Consumed by `profile.py` & `research.py`** | `profile.py:86-88` -> `Profile.search_calls_per_job = 5`; `research.py:53-55` slices queries to `[:profile.search_calls_per_job]`. |
| `search.max_results_per_search_call` | `10` | **Ignored (mismatch)** | Not read by `profile.py`; `research.py:59` hardcodes `limit=5` in `firecrawl_search`. |
| `search.max_pages_per_domain`, `max_documents_per_job` | `4` / `25` | **Ignored (mismatch)** | Not read by `profile.py`; `reader.py:19-20` hardcodes `MAX_DOCS = 10` and `OWN_SITE_PAGES = 3` (+1 homepage = 4), `budget = OWN_SITE_PAGES + 4` (7). |
| `search.request_delay_seconds` | `3.0` | **Enforced in V1 code (hardcoded)** | Not read from YAML; V1 `ComplianceGate.min_delay = 3.0` (`atlas/compliance.py:128`). |
| `search.respect_site_priority_drop_list`, `allow_search_when_channel_disabled` | `true` / `false` | **Ignored / hardcoded** | `research.py:99-100` skips search when `ch["search"]` is `False`; `research._search` filters against `refused_hosts` from V1 `register`, not `site_priority.yaml` drop list directly. |
| `channels.company_website.enabled` | `true` | **Consumed by `profile.py`** | Maps to `Profile.channels["own_site"] = True` (`profile.py:89-93`). |
| `channels.sec_edgar.enabled` | `true` | **Consumed by `profile.py`** | Maps to `Profile.channels["sec_edgar"] = True`. |
| `channels.gdelt.enabled` | `true` | **Consumed by `profile.py`** | Maps to `Profile.channels["news_mentions"] = True`. |
| `channels.web_search.enabled` | `false` | **Consumed by `profile.py`** | Maps to `Profile.channels["search"] = False`. |
| `channels.trade_rss_feeds.enabled` | `true` | **Ignored by `profile.py`** | Omitted from `names` in `profile.py:89`; `Profile.channels["stored_items"]` is hardcoded `True` (`profile.py:90`). Setting `trade_rss_feeds.enabled: false` in YAML would NOT turn off `stored_items` unless `_flatten()` maps it. |
| `channels.linkedin`, `blocked_domains`, `login_or_paywall`, `paid_databases` | `enabled: false`, `prohibited: true`, `locked_off: true` | **Enforced in code + ignored in `_flatten()`** | `_flatten()` skips `prohibited: true` and unknown channel names (`profile.py:92`); `planner.py` (`NEVER_CHANNELS`), `research.py`, `reader.py`, and `registry.py` never implement or allow them. |
| `compliance_and_privacy.*` (`require_compliance_gate`, `save_raw_page_text`, `save_quotes`, `allow_personal_data`, `allow_external_llm`, `missing_field_placeholder`) | guards | **Ignored by `profile.py`; enforced by models/modules** | Enforced independently in `ComplianceGate`, `Document.text` (`exclude=True`), `DataPoint.quote` (`QUOTE_MAX = 200`), `extract`/`report` (`ceo`/`contact = "to complete"`), and `llm.py` (`PROVIDERS = ("placeholder",)`). |
| `validation.*`, `checkpoints.*.stage/awaiting_status/mandatory/allow_*`, `metadata` | docs/metadata | **Documentation / metadata only** | Ignored by `_flatten()`. |

---

## 3. Safety Constraints Verification Evidence

| Safety Rule | Verified Enforcement & Test Evidence |
|---|---|
| **CP4 cannot be disabled** | `Profile.mode("CP4")` returns `"on"` (`atlas/v2/profile.py:56`); `Profile._modes` ignores any `CP4` override (`profile.py:39-40`). Verified by `tests/test_v2_profile.py::test_cp4_cannot_be_switched_off_and_bad_values_are_refused` and `tests/test_v2_engine.py::test_auto_and_off_modes_skip_pauses_but_cp4_is_always_on`. |
| **No automatic approval on timeout** | `batch.overdue` (`atlas/v2/batch.py:66-75`) returns overdue waiting jobs for reminder display (`routes_v2.py:59`) and never calls `decide` or mutates `Job.status`. |
| **LinkedIn & paid databases disabled** | `channels.linkedin` & `channels.paid_databases` are `enabled: false`, `prohibited: true`, `locked_off: true` in `config/v2/profile.yaml`; `_flatten()` rejects `prohibited: true` (`profile.py:92`); `planner.py:29` defines `NEVER_CHANNELS = ("linkedin",)`; `research.py:5-6` confirms neither channel exists. |
| **Blocked domains & login/paywall prohibited** | `research.collect` (`research.py:44, 104`), `reader.read_pages` (`reader.py:42-66, 71, 81`), `review.review_points` (`review.py:74-76`), and `ComplianceGate` refuse/skip blocked sites and 401/403/429 without bypass. Verified by `test_v2_research.py` and `test_v2_reader.py`. |
| **No AI model invoked** | `atlas/v2/llm.py:19-49` allows only `PROVIDERS = ("placeholder",)` and raises `ProviderNotApproved` for any other `ATLAS_LLM_PROVIDER`. Verified by `tests/test_v2_llm.py`. |
| **Personal data stays `"to complete"`** | `planner.py` never plans `ceo`/`contact`; `extract.py:176, 183` drops any quote where `contains_personal_data(quote)` is true; `report.py` keeps `ceo` and `contact` as `"to complete"` (`tests/test_v2_report.py::test_personal_fields_always_to_complete`, `tests/test_v2_engine.py::test_name_to_done_with_four_approvals`). |
| **Raw page text not persisted** | `Document.text = Field(default="", exclude=True)` in `atlas/v2/models.py:50` excludes page text from `model_dump(mode="json")` in `JobStore.save()` (`store.py:66`). |
| **12-hour reminder rule** | `config/v2/profile.yaml:89` (`initial_after_hours: 12`), `Profile.reminder_hours: float = 12` (`profile.py:20`), `batch.overdue(hours=12)` (`batch.py:66`), verified by `tests/test_v2_profile.py::test_the_shipped_profile_file_loads_with_the_expected_defaults`. |

---

## 4. Discrepancies & Questions Requiring Ragini's Confirmation

1. **`channels.trade_rss_feeds` vs `Profile.channels["stored_items"]`:** `atlas/v2/research.py:68` maps `"trade_rss_feeds"` to `"stored_items"` when filtering `job.plan.channels`, **but** `atlas/v2/profile.py:89-90` does not map `"trade_rss_feeds"` in `_flatten()` and hardcodes `chans = {"stored_items": True}`. Confirm whether `_flatten()` should read `channels.trade_rss_feeds.enabled`.
2. **`Profile` defaults vs `config/v2/profile.yaml` values (`search_calls_per_job`):** `Profile` model fallback is `2` (`profile.py:21`), while `config/v2/profile.yaml:148` sets `5`. Also `research._search` hardcodes `limit=5` (`research.py:59`) and `reader.py` hardcodes `MAX_DOCS = 10`, `OWN_SITE_PAGES = 3` instead of reading `search.max_results_per_search_call` (`10`) or `search.max_documents_per_job` (`25`). Confirm which numbers are authoritative.
3. **`checkpoints.CP4` invalid mode validation edge case:** In `Profile._modes` (`profile.py:39-40`), `if k == "CP4": continue` silently skips validation if a file configures `CP4: "bad_mode"` (and `Profile.mode("CP4")` always returns `"on"`), whereas `CP1`–`CP3` raise `ValueError`. Confirm whether rejecting invalid `"CP4"` strings (or `CP4: "off"`/`"auto"`) at load time is desired or whether forcing `"on"` silently via `Profile.mode("CP4")` is preferred.
4. **Job-wide rerun cap & `reviewers` list:** Confirm whether `reruns.max_total_reruns_per_job` (`6`) and `Profile.reviewers` should be wired in `_flatten()` / `Engine`, or left out for this stage.
5. **Quote rule wording settled (`00_PARENT2.md` §7):** `config/v2/profile.yaml` previously set `compliance_and_privacy.save_quotes: false` from Stage 1; updated to `save_quotes: true` / `max_quote_chars: 200` to match `00_PARENT2.md` §7 (`quotes only, 200 characters, no page text saved`) and `atlas/v2/models.py` (`QUOTE_MAX = 200`).
