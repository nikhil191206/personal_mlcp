"""Extraction for Version 2: turn collected documents into data points (value, source link, short quote, date).

Owner: Sachi (sachi.md Task 3). Engine contract (00_PARENT.md 4.3):

    extract(job, documents) -> list[DataPoint]

Rules only (atlas/v2/extract_rules.py), for the fields that sources state plainly: company, money, product, IP,
technology and cost fields, plus website. llm.complete is used only after a model is approved (parent rule 4),
so the assessment fields are not extracted here.

Citation guard: a data point is kept only if its quote is found word for word in the document text (spacing
aside) and its value is found in its quote. A quote is at most 200 characters, cut on word boundaries around
the value. A quote that contains personal data (a name, an e-mail, a phone number; checked with the Version 1
scrubber) is dropped, not edited, because an edited quote would no longer match its source.

New data points start as confidence "low", domain_status "new", conflict False, citation "pending"; review.py
sets the real values. Document text is only read here, never stored (parent rule 5).
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Callable, Optional
from urllib.parse import urlsplit

from atlas.v2.extract_rules import COMPANY_SCOPE, RULE_FIELDS, about_company, clean_location, find  # noqa: F401

QUOTE_MAX = 200
MAX_PER_FIELD = 3          # points of one field taken from one document


def _norm_space(text: str) -> str:
    return " ".join((text or "").split())


def _sentences(text: str) -> list[str]:
    flat = _norm_space(text)
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", flat) if s]


def cut_quote(sentence: str, start: int, end: int, limit: int = QUOTE_MAX) -> str:
    """At most `limit` characters of `sentence` around [start, end), cut on word boundaries, never cutting
    the value itself."""
    if len(sentence) <= limit:
        return sentence
    if end - start >= limit:
        return sentence[start:start + limit]
    spare = limit - (end - start)
    left = max(0, start - spare // 2)
    right = min(len(sentence), left + limit)
    left = max(0, right - limit)
    piece = sentence[left:right]
    if left > 0 and " " in piece[: start - left]:
        piece = piece[piece.index(" ") + 1:]
    if right < len(sentence) and " " in piece[(end - left):]:
        piece = piece[: piece.rindex(" ")]
    return piece.strip()


def quote_found(quote: str, text: str) -> bool:
    """Citation guard: the quote appears in the text word for word, ignoring spacing differences."""
    q = _norm_space(quote)
    return bool(q) and q in _norm_space(text)


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10] or None


def _mentions_company(sentence: str, company: str) -> bool:
    first = company.split()[0].lower() if company else ""
    return bool(first) and first in sentence.lower()


def points_from_document(company: str, doc, website: Optional[str] = None,
                         has_personal_data: Optional[Callable[[str], bool]] = None) -> list[dict]:
    """Data points (as dicts) from one document. `doc` needs url, text, published_at/retrieved_at.
    Sentences on the company's own website count without naming the company; elsewhere the sentence must
    name it, so facts about other companies on a news page are not taken."""
    text = getattr(doc, "text", None) or ""
    url = getattr(doc, "url", None) or ""
    if not text or not url:
        return []
    own_site = _same_site(url, website)
    date = _iso(getattr(doc, "published_at", None)) or _iso(getattr(doc, "retrieved_at", None))
    check = has_personal_data or contains_personal_data
    checked: dict[str, bool] = {}

    def personal(quote: str) -> bool:
        if quote not in checked:
            checked[quote] = bool(check(quote))
        return checked[quote]

    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    per_field: dict[str, int] = {}
    for sentence in _sentences(text):
        if not own_site and not _mentions_company(sentence, company):
            continue
        about = about_company(sentence, company)
        for field_id in RULE_FIELDS:
            if own_site and field_id in COMPANY_SCOPE and not about:
                continue
            for value, start, end in find(field_id, sentence):
                if per_field.get(field_id, 0) >= MAX_PER_FIELD:
                    break
                quote = cut_quote(sentence, start, end)
                if (field_id, value.lower()) in seen or value.lower() not in quote.lower():
                    continue
                if not quote_found(quote, text) or personal(quote):
                    continue
                seen.add((field_id, value.lower()))
                per_field[field_id] = per_field.get(field_id, 0) + 1
                out.append(_point(field_id, value, url, quote, date))
    out = _prefer_fuller_locations(out)
    if own_site and website:
        first = next(iter(_sentences(text)), "")
        quote = cut_quote(first, 0, min(len(first), 1)) if first else ""
        if quote and quote_found(quote, text) and not personal(quote):
            out.append(_point("website", _root(url), url, quote, date))
    return out


def _prefer_fuller_locations(points: list[dict]) -> list[dict]:
    """From one document keep "Espoo, Finland" and drop a bare "Espoo" found next to it."""
    places = [p["value"] for p in points if p["field_id"] == "location"]
    def shadowed(value: str) -> bool:
        return any(other != value and other.lower().startswith(value.lower() + ",") for other in places)
    return [p for p in points if not (p["field_id"] == "location" and shadowed(p["value"]))]


def _point(field_id: str, value: str, url: str, quote: str, date: Optional[str]) -> dict:
    return {"field_id": field_id, "value": value, "source_url": url, "quote": quote[:QUOTE_MAX],
            "source_date": date, "confidence": "low", "domain_status": "new", "conflict": False,
            "citation": "pending"}


def _host(url: Optional[str]) -> str:
    if not url:
        return ""
    return (urlsplit(url if "//" in url else f"//{url}").hostname or "").lower().removeprefix("www.")


def _same_site(url: str, website: Optional[str]) -> bool:
    a, b = _host(url), _host(website)
    return bool(a and b) and (a == b or a.endswith("." + b))


def _root(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme or 'https'}://{parts.netloc}"


def contains_personal_data(text: str) -> bool:
    """True when the Version 1 scrubber would change the text (a name, an e-mail, a phone number)."""
    from atlas.extract import scrub
    return scrub(text) != text


def extract_points(company: str, documents, website: Optional[str] = None,
                   has_personal_data: Optional[Callable[[str], bool]] = None) -> list[dict]:
    """Data points (as dicts) from all documents, one per (field, value, source). Same value from two sources
    gives two points, so review.py can count independent sources."""
    out: list[dict] = []
    for doc in documents or []:
        out.extend(points_from_document(company, doc, website, has_personal_data))
    return out


def extract(job, documents):
    """Engine step: DataPoints for job.company from the collected documents."""
    from atlas.v2.models import DataPoint
    return [DataPoint(**p) for p in extract_points(job.company, documents, getattr(job, "website", None))]
