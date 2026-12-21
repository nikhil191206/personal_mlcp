"""Loads the page-text fixtures in tests/fixtures/pages/ for the Version 2 extraction tests and the results table.

A fixture is a .txt file. Line 1 is "URL: <address>". Lines starting with "SAMPLE TEXT:" or "SAVED PAGE TEXT:" are a note and not part of
the page. startups.json lists the startups (company, website, files); expected.json holds the values checked by hand.
The five startups shipped here are invented sample texts. Real pages saved with tools/v2_extract_run.py
--save-fixtures use the same format and can be added to both json files."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

PAGES = Path(__file__).resolve().parent / "pages"


def load_doc(name: str, retrieved: str = "2026-12-21") -> SimpleNamespace:
    lines = (PAGES / name).read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("URL:"):
        raise ValueError(f"{name}: the first line must be 'URL: <address>'")
    url = lines[0].split(":", 1)[1].strip()
    text = "\n".join(line for line in lines[1:] if not line.startswith(("SAMPLE TEXT:", "SAVED PAGE TEXT:")))
    return SimpleNamespace(url=url, text=text, title=name, channel="fixture", published_at=None, retrieved_at=retrieved)


def load_startups() -> list[dict]:
    meta = json.loads((PAGES / "startups.json").read_text(encoding="utf-8"))
    return [{**s, "documents": [load_doc(f) for f in s["files"]]} for s in meta["startups"]]


def load_expected() -> dict:
    return json.loads((PAGES / "expected.json").read_text(encoding="utf-8"))
