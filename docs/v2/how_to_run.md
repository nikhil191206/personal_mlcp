# Version 2: how to run

Version 2 scouts one startup at a time: name -> plan -> **CP1** -> research -> **CP2** -> assess and review -> **CP3** -> report -> **CP4** -> PDF / DOCX / PPTX.

## 1. Set up (once)

```
git fetch origin
git checkout -b v2/<yourname>-next origin/v2/integration
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
copy .env.example .env
```
Fill `.env`: Databricks host and token (your own), catalog / schema / volume, `CONTACT_EMAIL`, and
`ATLAS_PATH_PREFIX=dev/<yourname>` so your test jobs do not mix with other people's. Never commit `.env`.
`FIRECRAWL_API_KEY` is optional; leave it empty and the web search channel stays off.

## 2. Test

```
python -m pytest -q
```
Expected: all pass, a few skipped (they wait for the TRL keys from Parth). Nothing in the tests uses the internet.

Known machine problem: if you see `No module named 'tests.fixtures'` or `tests.test_extract`, a stray package called
`tests` is installed in your Python `site-packages` and hides our `tests` folder. Fix: create an empty
`tests/__init__.py` and `tests/fixtures/__init__.py` on your own machine. **Do not commit them.**
If `python-docx` is missing, run `pip install -r requirements.txt` again.

## 3. Start the site

```
cd Final_UI
npm ci
npm run dev
```
This starts the API (port 8790) and the site. Open http://localhost:5180/startups. Stop any old copy of the site first
(it uses the same port).

## 4. Use it

1. **Startups -> Scout a startup**: type the name (website and focus are optional), or paste many names (one per line or a CSV) into the batch box.
2. **CP1**: check the searches and channels, edit if you want, **Approve**. Research now runs (about 1 to 3 minutes; the page updates by itself).
3. **CP2**: remove pages or facts you do not want, **Approve**.
4. **CP3**: check each fact against its source. **Confirm** trusts that website next time; **Reject** blocks every page of it and removes its facts.
5. **CP4**: read the report, edit text if needed, download PDF / DOCX / PPTX, give the final approval.
A reject at any checkpoint needs feedback and runs only that step again (at most 3 times). After 12 hours of waiting a reminder shows; nothing is ever approved by waiting.

## 5. Clean up your test jobs

```
python -m tools.v2_cleanup            # shows what would be deleted
python -m tools.v2_cleanup --yes      # deletes v2/jobs/*.json and v2/registry.json under YOUR prefix
```

## 6. If something looks wrong

| You see | Meaning |
|---|---|
| "Please note: <site> asked us to slow down" | The site answered "too many requests". We stopped reading it. Wait a few minutes and use Try again. |
| "<site> does not allow automatic reading (robots.txt)" | We respect it. The page is not read. |
| Report fields say "to complete" | No source said it (or it is personal data, which we never fill). |
| A job says "Stopped with a problem" | Open it and press **Try again**. The message tells what failed. |
