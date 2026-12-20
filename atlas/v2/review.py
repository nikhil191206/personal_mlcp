"""Review for Version 2: confidence, conflicts and website status for every data point.

Owner: Sachi (sachi.md Task 4). Engine contract (00_PARENT.md 4.3):

    review(job, feedback=None) -> list[DataPoint]      # confidence, conflicts, domain_status filled

Rules
    domain_status   from registry.status(url) (Ragini's atlas/v2/registry.py): trusted, new or blocked.
                    Data points from blocked sites are dropped.
    confidence      high   = an official source (the company's own website, or a site the registry trusts), or
                             at least two independent sites stating the same value
                    medium = one independent site that is not official
                    low    = no usable source (kept only so a person can see it)
    conflict        a field with more than one different value: every point of that field is marked
                    conflict = True and all are kept, for a person to decide at CP3.
    citation        left as it is: CP3 confirms or rejects. Rejected points are dropped.

Feedback (after a CP3 rejection): a site named after drop, remove, ignore, exclude or distrust (for example
"drop example.com") removes that site's points. Values are compared after light normalising (case, spacing,
"," and "." in numbers), so "1,200" and "1200" agree.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Callable, Optional

from atlas.v2.extract import _host, _same_site

DROP_WORDS = r"(?:drop|remove|ignore|exclude|distrust|block)"


def normalise_value(value) -> str:
    text = " ".join(str(value or "").lower().split()).strip(" .")
    if re.match(r"https?://", text):  # one website, however it is written: scheme, www and a last slash do not count
        text = re.sub(r"^https?://(?:www\.)?", "", text).rstrip("/")
    if re.fullmatch(r"\d{1,3}(?:[,.]\d{3})+", text):
        text = text.replace(",", "").replace(".", "")
    return text


def site_of(url: Optional[str]) -> str:
    """The site a URL belongs to, for counting independent sources (last two host labels, three for
    two-letter country domains such as example.co.uk)."""
    host = _host(url)
    parts = host.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "net", "ac", "gov"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def dropped_sites(feedback: Optional[str]) -> set[str]:
    if not feedback:
        return set()
    found = re.findall(DROP_WORDS + r"\s+(?:the\s+)?(?:site\s+|source\s+)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)",
                       feedback.lower())
    return {site_of(d) for d in found}


def _get(dp, name, default=None):
    return dp.get(name, default) if isinstance(dp, dict) else getattr(dp, name, default)


def _set(dp, **changes):
    if isinstance(dp, dict):
        return {**dp, **changes}
    if hasattr(dp, "model_copy"):
        return dp.model_copy(update=changes)
    from dataclasses import replace
    return replace(dp, **changes)


def _registry_status(url: str) -> str:
    from atlas.v2.registry import status
    return status(url)


def review_points(points: list, website: Optional[str] = None, feedback: Optional[str] = None,
                  status: Optional[Callable[[str], str]] = None) -> list:
    """The reviewed points, in their original order. Works on DataPoint objects or dicts."""
    status = status or _registry_status
    drop = dropped_sites(feedback)
    kept = []
    for dp in points:
        url = _get(dp, "source_url")
        if _get(dp, "citation") == "rejected" or site_of(url) in drop:
            continue
        domain_status = status(url)
        if domain_status == "blocked":
            continue
        kept.append(_set(dp, domain_status=domain_status))

    by_field: dict[str, list] = defaultdict(list)
    for dp in kept:
        by_field[_get(dp, "field_id")].append(dp)

    out_by_id = {}
    for field_id, group in by_field.items():
        values = {normalise_value(_get(dp, "value")) for dp in group}
        conflict = len(values) > 1
        sites_per_value: dict[str, set[str]] = defaultdict(set)
        for dp in group:
            sites_per_value[normalise_value(_get(dp, "value"))].add(site_of(_get(dp, "source_url")))
        for dp in group:
            value = normalise_value(_get(dp, "value"))
            official = (_same_site(_get(dp, "source_url"), website) or _get(dp, "domain_status") == "trusted")
            if official or len(sites_per_value[value]) >= 2:
                confidence = "high"
            elif _get(dp, "source_url"):
                confidence = "medium"
            else:
                confidence = "low"
            out_by_id[id(dp)] = _set(dp, confidence=confidence, conflict=conflict)
    return [out_by_id[id(dp)] for dp in kept]


def review(job, feedback: Optional[str] = None):
    """Engine step: job.data_points with domain_status, confidence and conflict filled; blocked and rejected
    points removed."""
    return review_points(list(job.data_points), getattr(job, "website", None), feedback)
