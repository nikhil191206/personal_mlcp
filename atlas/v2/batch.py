"""Batch upload and reminders. Owner: Nikhil.

parse_names: a list of startup names from pasted text or a CSV file.
dedupe: removes repeated companies (alias table), and companies that already have a job.
overdue: jobs that have waited for a person longer than the reminder time. It only lists them; nothing is ever
approved by waiting.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from atlas.clean import load_aliases, match_company, normalise_name
from atlas.v2.models import WAITING, Job

HEADERS = {"company", "name", "startup", "company name", "startup name"}
MAX_NAME = 120
MAX_NAMES = 200


def parse_names(text: str) -> list[str]:
    """One name per line (first column if it is a CSV), or names separated by commas or semicolons on one line."""
    text = (text or "").strip()
    if not text:
        return []
    rows: list[str] = []
    if "\n" in text:
        for cells in csv.reader(io.StringIO(text)):
            if cells:
                rows.append(cells[0])
    else:
        for part in text.replace(";", ",").split(","):
            rows.append(part)
    names = [r.strip() for r in rows]
    if names and names[0].casefold() in HEADERS:
        names = names[1:]
    return [n[:MAX_NAME] for n in names if n][:MAX_NAMES]


def _key(name: str, aliases: dict[str, str]) -> str:
    canonical = match_company(name, aliases) or name
    return normalise_name(canonical) or name.casefold()


def dedupe(names: Iterable[str], aliases: Optional[dict[str, str]] = None,
           existing: Iterable[str] = ()) -> tuple[list[str], list[dict]]:
    """(kept, removed). removed = [{"name", "reason", "same_as"}]."""
    aliases = load_aliases() if aliases is None else aliases
    seen: dict[str, str] = {_key(e, aliases): e for e in existing}
    kept: list[str] = []
    removed: list[dict] = []
    existing_keys = set(seen)
    for name in names:
        k = _key(name, aliases)
        if k in seen:
            reason = "already has a job" if k in existing_keys else "listed twice"
            removed.append({"name": name, "reason": reason, "same_as": seen[k]})
            continue
        seen[k] = name
        kept.append(name)
    return kept, removed


def overdue(jobs: Iterable[Job], hours: float = 12, now: Optional[datetime] = None) -> list[Job]:
    now = now or datetime.now(timezone.utc)
    limit = timedelta(hours=hours)
    out = []
    for job in jobs:
        if job.status in WAITING:
            waited = now - datetime.fromisoformat(job.updated_at.replace("Z", "+00:00"))
            if waited >= limit:
                out.append(job)
    return out
