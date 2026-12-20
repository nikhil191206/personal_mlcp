# Version 2: data model and storage

Code: `atlas/v2/models.py` (models), `store.py` (saving), `batch.py` (many names, reminders). Field list: `atlas/v2/fields.py` (41 fields in 6 blocks).

## Job (one startup)

| Field | Meaning |
|---|---|
| `job_id` | `job_<time>_<4 hex>`, also the file name |
| `company`, `website?`, `focus?` | what the user typed |
| `status` | `QUEUED`, `RUNNING`, `AWAITING_CP1`, `AWAITING_CP2`, `AWAITING_CP3`, `AWAITING_APPROVAL` (= CP4), `DONE`, `FAILED` |
| `step`, `feedback` | the phase now running (`plan`, `research`, `assess`, `report`) and the feedback it runs with after a reject |
| `plan` | `ResearchPlan`: `field_ids`, `queries`, `channels` |
| `documents` | `Document`: `doc_id`, `url`, `title`, `channel`, `published_at`, `retrieved_at`. The page text is in memory only (`text`, excluded when saved) |
| `data_points` | `DataPoint`: `field_id`, `value`, `source_url`, `quote` (cut to 200 characters), `source_date`, `confidence` (high / medium / low), `domain_status` (trusted / new / blocked), `conflict`, `citation` (pending / confirmed / rejected) |
| `assessment` | `answers`, `trl` (1 to 9, or none when there is no evidence), `trl_reason`, `is_draft` |
| `report` | `values` (exactly the 41 field ids; missing = "to complete"), logo and image paths, `versions` |
| `decisions` | every checkpoint decision: checkpoint, action (approve / edit / reject), feedback, edits, who, when |
| `iterations` | how many times each step was re-run (limit 3) |
| `notices` | plain-words messages for the reviewer (a site blocked or slow, a file skipped) |
| `error` | why a job is `FAILED` |

## Where it is saved (Databricks Volume, under your `ATLAS_PATH_PREFIX`)

- `v2/jobs/<job_id>.json` one file per job, written after every phase and every decision.
- `v2/registry.json` the source registry: trusted and blocked website families, with who decided and when.
Tests use `MemoryBackend` (same JSON, in memory), so they need no token.

## What is never saved
Page text, personal data (`ceo`, `contact` stay "to complete"), quotes longer than 200 characters. `tests/test_v2_privacy.py` checks this.

## Source registry
A site family (the registered domain, e.g. `sec.gov`) is `trusted`, `new` or `blocked`. CP3 **Confirm** trusts it; **Reject** blocks it and removes its facts. Families that Version 1 refuses stay blocked. `review.py` reads the status through `atlas.v2.registry.status(url)`.
