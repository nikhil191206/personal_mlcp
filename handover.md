# handover.md: backend to website handover

**Who this is for:** the teammate (and their Claude Code) who connects the finished backend to the website in `web/`.
**How to use it:** give Claude Code this file first, then say: "Read handover.md, then read the files it lists, run the checks in section 11, and connect the website to the backend. Do not change anything under `atlas/` without asking."

The backend is finished and tested (offline tests: run `.venv\Scripts\python.exe -m pytest -q`; about 800 pass). The React screens for the new stage-4 features also exist (written by Parth). What is left is to **run it end to end, check every screen against the real data, and fix wiring or wording** (section 11).

---

## 1. What the project is (30 seconds)

A rule-based scraping pipeline for **industrial-compressor market and technology news** for Atlas Copco (Group 8, VIT Pune). It collects pages only from websites that allow it (robots.txt, terms, polite delay), extracts the sentences that look like facts, groups copies of the same story, and produces reports (PPTX/PDF), a Streamlit helper app (`app/`) and a React website (`web/`). Everything is stored in a Databricks Unity Catalog Volume through `atlas/storage.py`. Nothing scraped is written to the laptop.

Rules that must never be broken:
- **A blocked website is never opened.** If a company's own site refuses us, we only report that it blocked us and gather coverage about the company from other allowed places.
- **No AI writes text.** Facts are single sentences copied from the page, with personal names replaced by `<PERSON>`. Nothing is paraphrased or generated.
- **No secrets in the repo or the browser.** The Databricks token, the Firecrawl key and any Hugging Face token live in `.env` (git-ignored). Never print, log or commit them.
- **Plain wording, no jargon, no emojis** on every screen.
- The website listens on 127.0.0.1 only, needs a password, refuses non-JSON POSTs.

## 2. Repository map (what to read)

| Path | What it is |
|---|---|
| `atlas/models.py` | **Every data shape** (pydantic). The contract between backend and website. Start here. |
| `docs/schemas/*.schema.json` | The same shapes as JSON Schema (`python -m atlas.contracts --check` verifies they are current). |
| `atlas/run.py` | The one command that runs everything: `python -m atlas.run`. |
| `atlas/blocked.py` | Pipeline B, the blocked-website pipeline (section 5). |
| `atlas/review.py` | Saving and loading the person's Correct / Wrong / Unsure marks and fact approvals. |
| `atlas/brain/` | The fact-scoring "brain" (rules, features, embedding, training, evaluation). Off by default (section 6). |
| `atlas/scout/search.py`, `atlas/scout/settings_store.py` | The search client (Firecrawl) with credit caps, and the saved settings. |
| `web/api/server.py` | The website's API (Starlette). Includes `routes_blocked.routes` and `routes_search.routes`. |
| `web/api/routes_blocked.py`, `web/api/routes_search.py` | API routes for the Blocked screen and "Find more sources". |
| `web/src/pages/*.jsx` | Screens: Overview, Search, Facts, Sources, Filters, Report, ReportView, Companies, **Blocked**, **FindSources**. |
| `web/src/api.js`, `web/src/components/ui.jsx`, `web/src/lib.js` | API calls and shared UI pieces. |
| `docs/brain.md`, `docs/brain_results.md` | How the brain works and its measured results. |
| `GUIDE.md`, `docs/guide.md` | The plain-words user guide. |
| `tools/label/` | The labelling page (a standalone HTML file) and its helpers. Not part of the website. |
| `prepare.md` | Pitch preparation notes. |

## 3. How to run everything

```powershell
cd "<repo>"
.venv\Scripts\python.exe -m pip install -r requirements.txt     # first time
copy .env.example .env     # then fill in the values (ask Nikhil); ATLAS_PATH_PREFIX=dev/<yourname> keeps your test data apart
.venv\Scripts\python.exe -m atlas.storage_check                  # must print PASS
.venv\Scripts\python.exe -m atlas.run                            # a full run (slow: 3 seconds between pages per site)
cd web
npm install
npm start                                                        # site + API on http://127.0.0.1:8765, prints the login
```
`npm run dev` runs the API and the Vite dev server on 5173 for development. Use a **test prefix** (`ATLAS_PATH_PREFIX=dev/<name>`) while testing so you never write into the shared data. Useful run flags: `--only SOURCE_ID`, `--max-items N`, `--no-discovery`, `--no-fallback`, `--no-blocked`, `--search-again` (spends search credits).

## 4. Where the data lives (Databricks Volume)

Read/write only through `atlas.storage` (`read_json`, `write_json`, `list_dir`, `exists`). Folders:

| Folder | Contents |
|---|---|
| `source_register/` | The list of allowed sources and their access status. |
| `raw/`, `clean/`, `facts/` | Per source: collected pages, cleaned items, kept facts. |
| `output/poc_<run_id>.json` | **The main result of a run** (`OutputEnvelope`, section 5.1). The website reads this. |
| `logs/<run_id>.json` | The run log: what was refused, why, how many pages, errors. |
| `blocked/<run_id>/<company_id>.json` | Blocked-website reports (`BlockedReport`, section 5.2). |
| `settings/` | Saved filters (`ScoutSettings`), fact decisions, `blocked_reviews.json`. |
| `scout/shortlist.json` | Output of "Find more sources" (`Shortlist`). |
| `search/` | The credit ledger and saved search results (caps: 40 credits per run, 900 per month). |
| `companies/`, `reports/` | Company profiles/one-pagers and generated reports. |
| `labelling/`, `models/` | Brain data (pool, labels, dataset, predictions) and model files. |

Run ids look like `20261206T160112Z`.

## 5. What the backend produces (the shapes the screens show)

### 5.1 `output/poc_<run_id>.json` (OutputEnvelope)
`items` is a list of `Item`. The fields a screen needs: `id`, `title`, `company`, `source_name`, `source_url`, `published_at` (may be null, never guessed), `key_facts` (list of sentences), `label` (`fact` or `claim`), `event_type`, `region`, `story_id`, `via_fallback` / `fallback_for` (this item replaces a refused source), `evidence_grade` (`official`, `read`, `headline_only`), `blocked_original_url`, `fact_model` and `fact_candidates` (only when the brain is on; each candidate has `text`, `score` 0 to 1, `kept`, `reasons`). The envelope also has `run_id`, `generated_at`, `scope`, `sources` (a per-source summary, including refusals), `stories` (`StoryCluster`: one story, several items), `settings_used` and `candidates_considered`. The own-brand flag (`is_own_brand`) is on the company profile in `companies/`, not on the item. **Always read the exact shape from `atlas/models.py` and `docs/schemas/Item.schema.json`.** All new fields are optional so older runs still load.

### 5.2 `blocked/<run_id>/<company_id>.json` (BlockedReport)
One file per company whose own website blocks us. Fields: `company`, `company_id`, `blocked_source_id`, `original_url` (the blocked site, **never opened**), `searched_at`, `queries`, `credits_used`, `notes` (plain-words findings), and `stories`. Each story has: `story_id`, `headline`, `headline_url`, `grade` (`official` = SEC filing; `read` = read from another allowed website; `headline_only` = only the title and link), `gathered_from` (list of `name, url, domain, read, item_id, why_not_read`), `also_reported_by`, `independent_sites`, `item_ids`, `review` (`status` waiting/correct/wrong/unsure, `by`, `at`).
`why_not_read` values: `robots` (robots.txt says no), `forbids_automation` (its terms forbid automation), `no_terms_page` (no terms page found), `social_media`, `error`. Known weakness: `error` also covers "page limit reached for this company"; the report's `notes` says so in words. Show the note.

### 5.3 `scout/shortlist.json` (Shortlist)
`generated_at`, `queries`, `credits_used`, `notes`, and `candidates` (`candidate_id, name, url, domain, tier 1-5, why_wanted, access allowed/not_allowed/unknown, trust_score 0-100, sample_headline`).

## 6. How the pipeline works (so you can explain the screens)

1. **A. Allowed sites.** For each source in the register: compliance gate (robots.txt, terms, 3 second delay, identified User-Agent, stop on 429/503) then collect, extract, clean, filter (compressor related, North America, credible source, recent). Output items with key facts.
2. **Switching.** If a site refuses or yields nothing and a watched company follows it, the run looks for coverage from other allowed sources and marks those items `via_fallback`.
3. **B. Blocked-website pipeline** (`atlas/blocked.py`). For a company whose own website blocks us: never open the blocked site. Look for SEC filings, then search (Firecrawl) the company and its headlines. For each result website, check access (robots + terms). Read it only if allowed; otherwise keep the headline and link. Merge copies of the same article (fuzzy match, token set ratio 90 or more). Show: "ABC's website blocked us (link, not opened). Information gathered from: ...; Not read: ... (reason)". A person marks each story **Correct / Wrong / Unsure**. If nothing else covers the company, at least its own search-result headlines are shown, with a note that the site was not opened.
4. **C. Find more sources.** Searches for new candidate websites, checks access and trust, writes a shortlist; a person adds candidates. Search costs credits (2 per 10 results) and is capped; the screen must show credits used and left and ask for confirmation before spending.
5. **Stories.** Items about the same company and event type are grouped into one story (`story_id`).
6. **The brain (optional).** A scoring model that decides which sentences are facts. Today the **rules are the default** and `fact_brain` is **off** in the saved settings. See `docs/brain_results.md`. If it is switched on, items carry `fact_model`, and each sentence in `fact_candidates` has a score and reasons (a question, advice, vague opening, advertising, cut off, off topic, no detail, page text).

## 7. API routes (all JSON, all behind the password and localhost guard)

| Route | Purpose |
|---|---|
| `GET /api/health`, `GET /healthz` | Health. |
| `GET /api/runs`, `GET /api/runs/{run_id}` | List runs; one run's output, log and summary. |
| `GET/POST /api/settings` | Read or save filters (saving starts a rerun). |
| `GET/POST /api/facts` | Facts with decisions and `brain` provenance; save approve/deny. |
| `GET/POST /api/sources` | Sources and the person's decisions. |
| `GET /api/rerun` | Status of a running rerun. |
| `POST /api/reports/{run_id}/{fmt}` | Build the brief (pptx/pdf) in memory. |
| `GET /api/companies/{run_id}`, `POST /api/companies/{run_id}/{company_id}/report/{fmt}` | Company list and one-pager. |
| `GET /api/blocked`, `GET /api/blocked/{run_id}` | Blocked reports of the latest or a given run, each story merged with its review. |
| `POST /api/blocked/review` | Body `{story_id, status: correct\|wrong\|unsure, by}`. Validated; saved to `settings/blocked_reviews.json`. |
| `GET /api/search/credits` | Credits used and left, caps. |
| `POST /api/sources/find` | Body `{"confirm": true}`; starts a search in the background; refuses past a cap. |
| `GET /api/sources/shortlist`, `POST /api/sources/add` | The shortlist and adding a candidate (`{candidate_id, by}`). |

Errors look like `{"error": "plain sentence", "detail": "..."}`. Keep that shape.

## 8. What each screen must show (and how it should look)

Match the existing style in `web/src/index.css` and `components/ui.jsx`: calm, plain, no emojis, no jargon, cards with clear headings.

- **Overview:** latest run time, sources read / refused, items kept, stories, a short "what changed" list.
- **Facts:** each fact sentence with its company, source link and date. If `fact_model` is set: a small score bar with the number and the line "selected by a scoring model"; a toggle **Show rejected candidates** listing `fact_candidates` that were not kept, each with its reasons in words. Without a model it looks as before. Own-brand companies are marked.
- **Sources:** allowed / refused sources with the reason in plain words; the **blocked-website section** lists blocked companies and links to the Blocked screen.
- **Blocked** (one card per story): headline and a grade label (**Official filing**, **Read from another website**, **Headline only**); "**ABC's website blocked us:** link (not opened)"; "**Information gathered from:**" the read links, then "**Not read:**" the others with the reason in words (robots.txt says no / its terms forbid automation / no terms page found / social media / error); the facts; "Also reported by"; when it was searched and credits used; **Correct / Wrong / Unsure** buttons that save with the person's name (remembered in the browser); a Wrong toggle to show or hide wrong stories; the calm empty state "No coverage found for this company. The search returned nothing we may read." plus any official filings; show the report's `notes`.
- **Find more sources:** credits used and left; a button that asks for confirmation before spending credits; progress state (`idle / running / failed`); the shortlist with trust score, access and sample headline; an **Add** button per candidate.
- **Companies / Report:** company one-pagers and the brief. Facts come only from `Item.key_facts`.

## 9. Current numbers (do not overstate them)

- Tests: about 800 pass offline.
- **Brain test result** (306 real test sentences, 13 good): rules precision 0.06, recall 0.31; model precision 0.15, recall 0.62. The model beats the rules but is far below the target (precision 0.90). Test labels for 150 of the sentences are AI-assisted (91% agreement with the team on a blind check). Details: `docs/brain.md`, `docs/brain_results.md`. So **keep the rules as the default** and show the scores as "experimental".
- Search credits: capped at 40 per run and 900 per month; the key is in `.env` as `FIRECRAWL_API_KEY`.

## 10. Known issues and limits (put them on the screens honestly)

- `why_not_read = "error"` also means "page limit reached"; read the company `notes`.
- Facts are single sentences. A sentence that needs the one before it ("His experience...") is rejected by design; showing neighbouring sentences is a planned next step, not built.
- Some real stories are headline only because the sites that cover them forbid automation.
- Search results are cached in `search/`; re-searching spends credits (`--search-again`).
- Own brands (`config/own_brands.yaml`): CompAir, Chicago Pneumatic and Leroi are not yet confirmed with Atlas Copco.

## 11. Your checklist (do these in order)

1. `pytest -q` passes; `python -m atlas.contracts --check` passes; `npm run build` in `web/` passes.
2. With a **test prefix**, run `python -m atlas.run --max-items 3`, then `npm start`, log in, and open every menu entry. Fix anything that errors or looks wrong.
3. Blocked screen: open the latest run, mark one story Correct, one Wrong, one Unsure; refresh; confirm the marks stay and `settings/blocked_reviews.json` contains them. Check the empty state and the Wrong toggle.
4. Find more sources: confirm the credit numbers, the confirmation step, and that a second click while running is refused.
5. Facts: open a run made with the brain on (set `fact_brain` on in a test prefix only) and compare 10 facts with their scores; then a run with it off and confirm nothing about scores shows.
6. Check that no token, key, or password appears in any response, page source, console or log.
7. Take screenshots of the Blocked screen (Ingersoll Rand is a good example), the Facts page and Find more sources for the slides.
8. Report anything you could not check. Do not claim a screen works unless you opened it.

## 12. Do not
- Do not open or fetch any blocked website from the app or the routes.
- Do not add anything that generates, summarises or rewrites facts.
- Do not edit `atlas/` modules owned by others (`models.py`, `blocked.py`, `search.py`, `extract.py`, `brain/`) without asking Nikhil; if a shape must change, regenerate the schemas with `python -m atlas.contracts` and update `docs/schemas`.
- Do not commit `.env` or any key. Do not change the path prefix of shared data.
