# pitch_prep.md: everything you need to explain the project tomorrow

Read part 1 and part 2 twice, skim parts 3 to 8, and keep part 10 (questions) and part 11 (numbers) open on the day. This file is written for you, Nikhil, as the person who built the backend, the blocked-website pipeline and the brain evaluation. `prepare.md` has the older detail on stages 1 to 3; this file covers the whole project including stage 4.

Honest rule for the whole pitch: **say what works, say what was measured, say what is weak.** The panel trusts a team that knows its own limits.

---

## Part 1: The story in 90 seconds (say this first)

"Atlas Copco wants to know who is building what in the industrial compressor market, so its team can spot companies and technology early. We built a **rule-based scouting pipeline**. It reads news and company pages from websites that **allow** automated reading, pulls out the sentences that look like real facts, groups copies of the same story, and turns the result into a report and a small website.

Three things make it different from a simple scraper.

1. **It is polite and legal by design.** Before reading any site it checks robots.txt and the site's terms, waits 3 seconds between requests, identifies itself, and stops if the site says slow down. If a site refuses us, we never open it.
2. **For blocked websites we still try to help.** If a company's own site blocks us, we gather what other allowed sources say about that company (SEC filings and news found by search) and show it clearly, with a person marking each story Correct or Wrong. If nothing exists, we at least show the headline.
3. **Nothing is made up.** No AI writes text. Every fact is a real sentence copied from a real page, with personal names removed, and it links back to its source. A small scoring model, a 'brain', can choose which sentences count as facts. We measured it honestly and it is still experimental.

Everything is stored in Databricks, not on laptops. The team built it in stages over about two months."

---

## Part 2: The problem and what the client asked for

- **Client:** Atlas Copco, Compressor Technique business area (compressors, dryers, vacuum, blowers, nitrogen generators).
- **Need:** see competitors, new products, acquisitions, partnerships and technology moves in North America without a person reading hundreds of pages.
- **Client feedback after the first meeting:** our first design was over-engineered. They want a simple proof of concept, results before cleverness, **no scraped data on laptops**, and everything explainable.
- **So our principles:** simple, rule-based, explainable, compliant, stored in the cloud, honest about limits.

---

## Part 3: How the system works (the pipeline)

Draw this on a whiteboard if asked:

```
sources list  ->  compliance gate  ->  collect pages  ->  extract facts  ->  clean (remove personal names)
     ->  filter (relevant? North America? credible? recent?)  ->  group stories  ->  output + reports
                         |
                         +-- if a site refuses: switch to coverage from other allowed sources (labelled)
                         +-- if the company's own site is blocked: blocked-website pipeline (B)
                         +-- find more sources (C), a person approves new sites
```

Step by step, in plain words, with the file that does it:

| Step | What happens | Why | File |
|---|---|---|---|
| Source register | A list of websites with their access status (allowed, refused, needs permission) | We only read what we are allowed to | `config/sources.yaml`, `atlas/compliance.py` |
| Compliance gate | Checks robots.txt, terms of use, waits 3 s, sends an identified User-Agent, stops on 429/503 | Legal and polite; this is the first thing a reviewer will ask about | `atlas/compliance.py` |
| Collect | Fetches pages through the gate, up to 20 per source | Controlled volume | `atlas/collect.py` |
| Extract | Finds title, date, company, product, technology, and picks key sentences | Turns a web page into a structured record | `atlas/extract.py` |
| Clean | Replaces personal names, emails, phone numbers with placeholders such as `<PERSON>` | Privacy; we are not here to collect personal data | `atlas/clean.py`, Presidio in `extract.py` |
| Filter | Keeps items that are about compressors, in North America, from a credible source, and recent | Removes noise | `atlas/filter.py` |
| Stories | Groups items about the same company and event into one story | A reader should see one story, not five copies | `atlas/scout/stories.py` |
| Output | `output/poc_<run_id>.json`, a log, reports (PPTX/PDF), one-pagers | The deliverables | `atlas/run.py`, `atlas/report/` |
| Website | React site over a small Python API; plus a Streamlit helper app | Let people browse, approve and review | `web/`, `app/` |

**Storage:** a Databricks Unity Catalog Volume, accessed only through `atlas/storage.py`. No scraped file is written locally. A test (`storage_check`) proves nothing leaked to disk.

**Why rule-based instead of an AI model for everything?** Rules are explainable ("this sentence was rejected because it is a question"), cheap, fast and auditable. The client asked for simple. We only added a learned model for one narrow job (scoring sentences), and kept the rules as the default.

---

## Part 4: Compliance (expect questions here)

- **robots.txt** is read and obeyed. We implemented the RFC 9309 rule (the most specific matching rule wins, `*` and `$` supported, crawl-delay respected) ourselves in `RobotRules` because the standard library parser mishandled some real files.
- **Terms of use** are checked; if a site forbids automation we do not read it, even if robots.txt allows it.
- **3 seconds between requests**, an identified User-Agent with a contact address, and a stop on HTTP 429/503.
- **A blocked website is never opened**, not by the pipeline, not by the website routes, not by search. We only report that it blocked us and where it is.
- **Personal data:** names, emails and phone numbers are replaced before storing.
- **No paywalled or login content.** If access is unknown, the source is marked for permission and not read.
- **Search results from a paid API (Firecrawl)** only list pages; we then apply the same access check to every result website before reading it.

If asked "is this legal?": "We follow robots.txt and each site's terms, rate-limit ourselves, identify ourselves, store only short factual sentences with links back, and never access a site that refuses us. We are not lawyers, so permission-needed sources are listed for Atlas Copco to decide."

---

## Part 5: Stage 4, what I built (the main part of your story)

### 5.1 The blocked-website pipeline (B)
**Problem:** some important companies (for example Ingersoll Rand) block automated reading on their own sites. Skipping them leaves a hole in the market picture.
**Solution (`atlas/blocked.py`):**
1. Never open the blocked site.
2. Look for the company's **SEC filings** (official, public, structured). These are graded "Official filing".
3. Use **search** (Firecrawl) for the company and its headlines.
4. For each result website, run the **access check** (robots + terms). If allowed, **read** it ("Read from another website"). If not, keep only **headline and link** ("Headline only"), with the reason in words: robots.txt says no / its terms forbid automation / no terms page found / social media.
5. **Merge copies** of the same article across websites using fuzzy text matching (rapidfuzz token-set ratio of 90 or more).
6. Show everything with provenance: "Ingersoll Rand's website blocked us (link, not opened). Information gathered from: ... Not read: ...".
7. A person marks each story **Correct, Wrong or Unsure**; marks are saved with their name.
8. If nothing else covers the company, we still show its own headlines (as the search service listed them), so the screen is never empty without explanation.

**Why this design:** it keeps the compliance promise (never open a blocked site) while still delivering value, and the human review makes the output trustworthy.

**Budget control:** search costs credits (2 per 10 results). Caps: 40 credits per run, 900 per month, tracked in a ledger, with a confirmation before spending.

### 5.2 Find more sources (C)
Searches for new candidate websites (trade news, associations, company news pages), checks access, scores trust (0 to 100) and tier (1 to 5), and writes a shortlist. A person adds candidates. Nothing is added automatically.

### 5.3 The brain layer (fact scoring)
**Goal:** decide which sentences are real, useful facts. A good fact: a complete sentence, says who did what, has a concrete detail (number, date, name, place), makes sense alone, and reports news.
**Design:**
- **Hard rules first:** questions, advice ("learn how"), advertising, vague openings ("These...", "It..."), cut-off text, page text (menus, cookies), off-topic and generic statements are rejected by rules.
- **A small learned scorer:** each sentence is turned into numbers by a **frozen** English sentence-embedding model (`all-MiniLM-L6-v2`, run with ONNX Runtime, 384 numbers per sentence) plus a few grammar features; a small **logistic regression** classifier gives a score from 0 to 1.
- **Extractive only:** the model never writes anything; it only keeps or rejects sentences.
- **Rules stay the default** unless the model is measurably better (decision D10: precision at least as good with recall within 0.05, and the target is precision 0.90 and recall 0.70).

**Why these choices:**
- *Frozen embedding + small classifier:* we only had about 450 real labelled sentences. A big model would overfit and be hard to explain. A frozen pretrained embedding plus a simple classifier works with little data and trains in seconds.
- *Logistic regression:* simple, fast, calibrated scores, easy to explain.
- *ONNX Runtime:* runs the embedding model without a heavy deep-learning framework, so the project stays light.
- *Synthetic training data:* real labelled data was scarce (only about 40 good sentences). We generated 600 realistic examples (300 good, 300 bad) with company names that are invented, in the same style as real sentences, including hard negatives (sentences that look like facts but are advice or advertising) and off-topic noise (energy policy, shops). Synthetic data is used **only for training, never for testing**, because testing on data we wrote ourselves would only prove the model learned our writing.
- *Real test only:* the test set contains only real sentences from websites the model never saw in training.

### 5.4 Labelling
We built a standalone labelling page (`tools/label/index.html`): open it, pick your name, label your share of sentences (good, or bad with one of eight reasons), and submit. A written guide (`docs/labelling_guide.md`) defines good and the eight bad reasons. Team agreement on the 30 shared sentences was 76% (below our 80% bar), which taught us the guide needed sharper rulings.

### 5.5 Contracts, reviews, wiring
- Every data shape is a pydantic model (`atlas/models.py`) with JSON Schemas (`docs/schemas/`); a command checks they stay in sync. This is the contract the website relies on.
- The review file (`settings/blocked_reviews.json`) stores Correct/Wrong/Unsure marks.
- `atlas/run.py` wires blocked pipeline and brain into the one-command run.

---

## Part 6: The results, and how to explain precision and recall

**Simple explanation (use a spam filter or a fishing net):**
- **Precision** = of the things we kept, how many were actually good. "When the system says this is a fact, how often is it right?" Precision 0.15 means about 1 in 7 kept sentences was a real fact.
- **Recall** = of all the real facts that exist, how many did we find. Recall 0.62 means we found about 6 of every 10 real facts.
- There is a trade-off: keep everything and recall is perfect but precision is awful; be very strict and precision rises but you miss facts.
- **Confidence interval** = how much to trust a number. With only 13 good sentences in the test, the real value could be much higher or lower, so we report a range.

**What we measured (test set: 306 real sentences, only 13 good):**

| | Precision | Recall | Accuracy |
|---|---|---|---|
| Rules (today's default) | 0.06 | 0.31 | 0.75 |
| Brain (model) | 0.15 | 0.62 | 0.83 |

- The model **beats the rules** on both, and rejects many more junk sentences (it correctly rejected all questions, all cut-off text and 94% of advice).
- It is **far from the target** (precision 0.90, recall 0.70). It still keeps 46 of 293 bad sentences, mostly advertising, vague references and off-topic energy news.
- **Why so low?** (1) The first labelling pool was random, so almost nothing in it was about compressors (only 6 good in the test); (2) real good sentences are rare, about 5 to 15%, so even a small false-keep rate swamps precision; (3) tiny test set; (4) the rules themselves score only 0.06 precision on this data, so the baseline is weak too.
- **History of the experiment (tell this, it shows rigour):** round 1 on the random pool gave model P 0.20 / R 0.33 vs rules 0.06 / 0.67 with only 6 good test sentences, which was not meaningful. We then built a focused pool (compressor keywords, held-out sources only, chosen by rule and seed, never by model score), added energy-policy off-topic examples to training, retrained, and re-evaluated on the larger test set.
- **Who labelled the 150 new test sentences:** an AI assistant, following the written guide strictly, because the team had no time. We checked this first: blind-labelling 100 older sentences and comparing with the team gave **91% agreement, kappa 0.74**. Be upfront: these test labels are AI-assisted; a stricter labeller means the model's measured precision may be understated if humans would call more sentences good.
- **Decision:** the rules stay the default for the demo; the brain is shown as an experiment with an honest result and a clear next step.

**Key lessons to say out loud:**
1. The test set matters more than the model.
2. Never test on synthetic data.
3. Report intervals when the test is small.
4. Do not change labels after seeing results unless the guide itself was wrong, and record why.

---

## Part 7: Tools and libraries, and why each was chosen

| Choice | Why |
|---|---|
| **Python 3.12** | Team standard; best libraries for scraping and ML |
| **httpx** | HTTP client with timeouts and control over redirects (each hop re-checked by the gate) |
| **trafilatura** (used in `extract.py`) | Pull main article text from messy HTML |
| **Presidio + spaCy** | Detects personal names, emails and phone numbers; we added an allow-list so company names are not mistaken for people |
| **rapidfuzz** | Fast fuzzy matching to merge copies of the same article |
| **pydantic** | Strict, validated data shapes; the contract with the website |
| **Databricks SDK + Unity Catalog Volume** | Shared cloud storage required by the client; nothing local |
| **ONNX Runtime + tokenizers + huggingface_hub** | Run a sentence-embedding model without PyTorch |
| **all-MiniLM-L6-v2** | Small, fast, widely used English sentence embedding (384 numbers); good enough for classification with little data |
| **scikit-learn (logistic regression) + joblib** | Simple, explainable classifier and model file |
| **Firecrawl search API** | Official, paid, rule-following search service; chosen over a free crawler because it is an official API with clear terms and a predictable cost (2 credits per 10 results). A free tool (FreeCrawl) does not give the same reliability or clear terms |
| **Starlette (API) + React/Vite (site)** | A small local API and a modern front end; localhost-only, password, JSON-only for safety |
| **Streamlit** | Quick helper app for the team (`app/`) |
| **python-pptx, reportlab, matplotlib** | Reports and one-pagers |
| **pytest** | About 800 offline tests; every module is tested without network |

**Why Firecrawl and not just Google?** Scraping Google results breaks Google's terms. A search API is the legitimate way.

---

## Part 8: What we can do next (future work)

1. **Show context around a fact** (the sentence before and after, verbatim, in a lighter style). This recovers facts like "It will employ 400 people." that need their neighbour. Still extractive, so it keeps the "no generated text" rule.
2. **A bigger, human-labelled, compressor-focused test set** (a few hundred sentences, several people), to measure the brain properly and tune its threshold.
3. **Bigger real training set**, then retrain; add hard negatives from the false keeps (advertising, vague references).
4. **Better "company" resolution** so "the company" or "the Group" sentences can be tied to the right company safely.
5. **More sources** via Find more sources, with Atlas Copco's permission for sources that need it.
6. **Scheduled runs and alerts** (a weekly run, an email when a watched company has a new story).
7. **Per-company watchlists and trends** (product launches over time, acquisitions timeline).
8. **Own-brand confirmation** with Atlas Copco (CompAir, Chicago Pneumatic, Leroi).
9. **Cleaner error reasons** in the blocked report (separate "page limit reached" from "error").

---

## Part 9: Demo script (5 minutes)

1. (30 s) Overview page: latest run, how many sources were read and how many refused, and why.
2. (60 s) Sources page: show one refused source with the reason in words. "We never opened it."
3. (90 s) **Blocked screen** for Ingersoll Rand: the headline, the grade label, "website blocked us (link, not opened)", "Information gathered from", "Not read" with reasons. Click Correct on one story and Wrong on another; reload to show they are saved.
4. (45 s) Facts page: a fact with its source link; if the brain is shown, point out the score bar and "Show rejected candidates" with reasons in words.
5. (45 s) Find more sources: credits used and left, the confirmation before spending, the shortlist with trust scores.
6. (30 s) Report: open the generated brief / one-pager.
7. (30 s) Close with the numbers (part 11) and the next steps (part 8).

**If something fails live:** say so calmly, show the saved screenshot, and continue. Never improvise a number.

---

## Part 10: Questions you may get, with answers

**Why not just use ChatGPT/an LLM to summarise?** The client wanted explainable, traceable output. An LLM can invent details. Our facts are real sentences with a link. We could use an LLM later only to *choose* sentences, not to write them.

**Is the model good?** Honestly: it beats the rules (precision 0.15 vs 0.06, recall 0.62 vs 0.31) but it is far from our target of 0.90 precision. The test has only 13 good sentences, so it is a rough measure. That is why rules remain the default and the model is experimental.

**Why is precision so low?** Real facts are rare in web text (about 5 to 15% of sentences), many sentences look like facts but are advertising or need the previous sentence, and the baseline rules are weak too.

**Did you cheat by training on synthetic data?** Synthetic data is only in training. The test set is 100% real sentences from websites the model never trained on. We checked that no source appears in both.

**Who labelled the data?** Four team members labelled the first pool; 76% agreement on the shared sentences. The second test pool (150 sentences) was labelled by an AI assistant following the written guide, after a blind check against the team's labels (91% agreement, kappa 0.74). We disclose this in the docs.

**Why did the team labels disagree?** The guide had gaps (for example sentences with a name placeholder, or "the company ..."). We recorded rulings and asked for the guide to be updated.

**What happens when a site blocks you?** We never open it. We say it blocked us, then gather coverage about that company from other allowed sources, show where each piece came from and why other pages were not read, and let a person mark each story Correct or Wrong.

**How do you avoid collecting personal data?** Names, emails and phone numbers are replaced before anything is stored.

**How do you avoid being blocked or causing harm?** 3-second delay, identified User-Agent, robots.txt and terms respected, stop on 429/503, small page limits per source.

**Why Databricks?** The client asked that no data live on laptops; Databricks Volume is the shared, controlled store; everything goes through one storage module.

**What does it cost to run?** The scraping is free. Search costs credits: 2 per 10 results, capped at 40 per run and 900 per month.

**What are the biggest limitations?** (1) Sentences are judged one at a time, so facts that need context are missed; (2) tiny, partly AI-labelled test set; (3) many valuable sites forbid automation, so some stories are headline-only; (4) North America focus; (5) a model that is not yet reliable enough to be the default.

**What did you personally do?** (Adapt) Contracts and data shapes; the blocked-website pipeline; the embedding runtime; the review system and run wiring; the compliance robots.txt rule parser; the labelling page and pool builder; the evaluation of the brain, including the focused test set and the blind agreement check; bug fixes (company names turned into `<PERSON>`, text decoding); handover for the website.

**What would you do with one more week?** Build the context-around-fact feature, label a few hundred compressor-focused sentences with the whole team, retrain, and re-evaluate.

**How do you know the numbers are right?** The evaluator is tested on hand-calculated examples; intervals come from 1,000 bootstrap resamples with a fixed seed; the same command reproduces the table.

**What is kappa?** Agreement between two labellers corrected for chance. 1 is perfect, 0 is chance. Ours was 0.74 on the blind check, which is considered good.

---

## Part 11: Numbers cheat sheet

- Sources checked per run: 14 (some allowed, some refused or permission-needed).
- Pages per source: up to 20, 3 s between requests.
- Tests: about 800 pass offline.
- Labelled real sentences: 449 (299 from the first pool, 150 from the focused pool); synthetic: 600 (300 good, 300 bad), training only.
- Brain test: 306 real sentences, 13 good. Rules P 0.06 / R 0.31. Model P 0.15 / R 0.62. Intervals are wide (model recall 0.33 to 0.88).
- Targets: precision 0.90, recall 0.70. **Not met.**
- Team label agreement on the first shared 30: 76%. AI vs team blind check: 91%, kappa 0.74.
- Search: 2 credits per 10 results; 40 per run; 900 per month.
- Embedding model: all-MiniLM-L6-v2, 384 numbers per sentence, max 128 tokens.
- Latest full run (20261206T160112Z): 14 sources, 7 refused, 48 items, 46 stories, 0 errors (part 13).

---

## Part 12: Glossary (say these words confidently)

- **robots.txt:** a file where a website says what automated tools may read.
- **Compliance gate:** our code that checks permission and waits before every request.
- **Extractive:** the output is copied sentences, never newly written text.
- **Embedding:** turning a sentence into a list of numbers that capture its meaning.
- **Frozen:** the embedding model is not retrained, only used.
- **Classifier / logistic regression:** a small model that outputs a probability from those numbers.
- **Precision / recall / F1:** see part 6; F1 is their combined score.
- **Confidence interval (bootstrap):** a range showing how uncertain a number is, found by re-sampling the test set 1,000 times.
- **Baseline:** the thing we compare against (today's rules).
- **Synthetic data:** examples we generated ourselves; training only.
- **Hard negative:** a bad example that looks like a good one (so the model learns the difference).
- **Held-out source:** a website whose sentences appear only in the test set.
- **Provenance:** where a fact came from (source, link, date, how it was read).
- **Contract:** the agreed data shape between backend and website.
- **Unity Catalog Volume:** Databricks' shared file storage we use.

---

## Part 13: The final run (run id 20261206T160112Z, no path prefix, rules as default)

- **14 sources checked; 7 refused** by the compliance gate (CAGI, PR Newswire, Plant Services, Plant Engineering, Ingersoll Rand, Business Wire, Sundyne) because of blocked status, robots.txt or terms that forbid automation. The refusals are findings, not errors. **0 errors.**
- **48 items kept, 46 stories** (1 story seen in 2 or more sources), from 17 sources including fallbacks. Examples of pages read: Compressed Air Best Practices (17 of 20 passed the filter), Quincy, Sullair, FS-Elliott, Burckhardt, DOE.
- **Switching:** because Ingersoll Rand's own site refused us, the run followed the company and found coverage from another allowed source (Compressed Air Best Practices).
- **Blocked-website pipeline:** Ingersoll Rand gave **3 official SEC-filing stories** (7 filings found); Sundyne has no US stock ticker on file, so no filings and "No coverage found". **Search was switched off in this run, so 0 credits were spent.** (When it is switched on, it adds news coverage and headlines; say that honestly if asked why Ingersoll Rand shows only filings.)
- **Brain:** off, so facts were chosen by the rules.
- The run's own check "local data check" flagged the two `.md` files created in the repo while the run was going; no scraped data was written to the laptop.
- 30 URLs were refused during collection (all logged with the reason).

To refresh: `python -m atlas.run` (a few minutes, 3 s between pages).
