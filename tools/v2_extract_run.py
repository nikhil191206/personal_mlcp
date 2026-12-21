"""Run Version 2 research and extraction for one startup and print the data points (sachi.md next stage, task 1).

    python -m tools.v2_extract_run "Hyperloop TT" --website https://www.hyperlooptt.com
    python -m tools.v2_extract_run "Hyperloop TT" --website https://www.hyperlooptt.com --website-only
    python -m tools.v2_extract_run "Hyperloop TT" --website https://www.hyperlooptt.com --website-only --save-fixtures

Without --website-only the run is the engine's research step: research.collect (stored items, SEC filings, news
mentions, the company's own site, pages read) and then extract.extract. It needs the Databricks settings in .env.
--website-only reads only the company's own website (and the few pages the reader adds) and needs no storage.

Every page goes through the Compliance Gate in atlas/v2/reader.py: robots.txt, a polite wait per site, blocked site
families skipped. Nothing is fetched here by any other route.

--save-fixtures writes a small trimmed text file per page read into tests/fixtures/pages/ (first line "URL: ...").
Only sentences that gave a data point, plus the first three sentences, are kept, and a sentence with personal data
is dropped. These files are test fixtures only. Add the printed entry to startups.json and write the correct values
by hand in expected.json.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "pages"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "page"


def collect_documents(company: str, website: str | None, website_only: bool):
    from atlas.v2.models import Document, Job
    from atlas.models import make_item_id, utc_now_iso
    job = Job(company=company, website=website)
    if website_only:
        if not website:
            raise SystemExit("--website-only needs --website")
        from atlas.v2.reader import read_pages
        doc = Document(doc_id=make_item_id(website), url=website, title=f"{company} website", channel="own_site",
                       retrieved_at=utc_now_iso())
        return job, read_pages([doc])
    from atlas.v2 import planner, research
    job.plan = planner.plan(job, None)
    return job, research.collect(job)


def trimmed_text(company: str, doc, points: list[dict], website: str | None) -> str:
    """The first three sentences and every sentence that gave a data point, without personal data."""
    from atlas.v2.extract import _sentences, contains_personal_data
    sentences = _sentences(doc.text)
    wanted = {p["quote"] for p in points if p["source_url"] == doc.url}
    keep = []
    for i, sentence in enumerate(sentences):
        if i < 3 or any(q in sentence for q in wanted):
            if not contains_personal_data(sentence):
                keep.append(sentence)
    text = " ".join(keep)
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("company")
    ap.add_argument("--website")
    ap.add_argument("--website-only", action="store_true", help="read only the company's own website")
    ap.add_argument("--save-fixtures", action="store_true", help="save trimmed page texts in tests/fixtures/pages/")
    args = ap.parse_args(argv)

    from atlas.v2 import extract, fields as F
    job, docs = collect_documents(args.company, args.website, args.website_only)
    read = [d for d in docs if d.text]
    print(f"{len(docs)} documents, {len(read)} with page text")
    for d in docs:
        print(f"  {'text' if d.text else '----'}  {d.channel:14} {d.url}")
    points = extract.extract_points(args.company, docs, args.website)
    filled = {}
    for p in points:
        filled.setdefault(p["field_id"], []).append(p)
    print(f"\n{len(points)} data points, {len(filled)} of {len(F.FIELDS)} fields filled\n")
    for field_id in F.FIELD_IDS:
        for p in filled.get(field_id, []):
            print(f"{field_id:22} {p['value'][:60]:60} {p['source_url']}")
            print(f"{'':22} \"{p['quote'][:150]}\"")
    missing = [f for f in F.research_field_ids() if f not in filled]
    print(f"\nnot found: {', '.join(missing)}")

    if args.save_fixtures:
        FIXTURES.mkdir(parents=True, exist_ok=True)
        names = []
        for i, d in enumerate(read, 1):
            name = f"real_{slug(args.company)}_{i}.txt"
            body = trimmed_text(args.company, d, points, args.website)
            (FIXTURES / name).write_text(
                f"URL: {d.url}\nSAVED PAGE TEXT: trimmed on {date.today().isoformat()}, test fixture only, "
                f"no personal data.\n{body}\n", encoding="utf-8")
            names.append(name)
        print("\nSaved. Add this to tests/fixtures/pages/startups.json and write the correct values by hand in "
              "expected.json:")
        print(f'    {{"company": "{args.company}", "website": "{args.website or ""}", "files": {names}}}'
              .replace("'", '"'))
    return 0


if __name__ == "__main__":
    sys.exit(main())
