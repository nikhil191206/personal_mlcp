"""Review for Version 2: confidence, conflicts and website status for every data point.

Owner: Sachi (sachi.md Task 4). Engine contract (00_PARENT.md 4.3):

    review(job, feedback=None) -> list[DataPoint]      # confidence, conflicts, domain_status filled

Rules
    domain_status   from registry.status(url) (Ragini's atlas/v2/registry.py): trusted, new or blocked.
    confidence      high   = an official source (the company's own website, or a site the registry trusts)
                    medium = a new site that is not official
                    low    = no source address, a blocked site or a rejected citation
                    Two or more independent sites stating the same value raise the level by one (medium to high).
    conflict        only for fields with one true value (fields.SINGLE_VALUE_IDS: location, founded, employees,
                    patent_count, website). When such a field has two different values, every usable point of it
                    is marked conflict = True and all are kept, for a person to decide at CP3. "Espoo" and
                    "Espoo, Finland" agree. Fields that can hold several values (investors, products, operating
                    limits ...) never conflict.
    nothing is dropped here: a point from a blocked site keeps domain_status "blocked", a rejected citation keeps
                    citation "rejected", and a site named in the reviewer's feedback is marked citation "rejected".
                    All three stay in the list, with confidence "low", so the reviewer sees why a value is not used;
                    reports and the TRL ignore them. `unused_reasons` lists them with the reason.

Feedback (after a CP3 rejection): a site named after drop, remove, ignore, exclude or distrust (for example
"drop example.com") marks that site's points as rejected. Values are compared after light normalising (case, spacing,
"," and "." in numbers), so "1,200" and "1200" agree.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Callable, Optional

from atlas.v2 import fields as F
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


def _agree(field_id: str, a: str, b: str) -> bool:
    """Two values of one field say the same thing. Numbers compare after normalising; a place agrees with a
    fuller form of itself ("Espoo" and "Espoo, Finland")."""
    na, nb = normalise_value(a), normalise_value(b)
    if na == nb:
        return True
    if field_id == "location":
        return na.startswith(nb + ",") or nb.startswith(na + ",")
    return False


def _usable(dp, drop: set[str], status_of: str) -> bool:
    return (_get(dp, "citation") != "rejected" and status_of != "blocked" and site_of(_get(dp, "source_url")) not in drop)


def review_points(points: list, website: Optional[str] = None, feedback: Optional[str] = None,
                  status: Optional[Callable[[str], str]] = None) -> list:
    """The reviewed points, all of them and in their original order. Works on DataPoint objects or dicts."""
    status = status or _registry_status
    drop = dropped_sites(feedback)
    staged = []                       # (point, usable)
    for dp in points:
        url = _get(dp, "source_url")
        domain_status = status(url) if url else _get(dp, "domain_status", "new")
        if site_of(url) in drop:
            dp = _set(dp, citation="rejected")
        staged.append((_set(dp, domain_status=domain_status), _usable(dp, drop, domain_status)))

    by_field: dict[str, list] = defaultdict(list)
    for dp, ok in staged:
        if ok:
            by_field[_get(dp, "field_id")].append(dp)

    result: dict[int, dict] = {}
    for field_id, group in by_field.items():
        clusters: list[list] = []     # points that agree with each other
        for dp in group:
            for cluster in clusters:
                if _agree(field_id, _get(dp, "value"), _get(cluster[0], "value")):
                    cluster.append(dp)
                    break
            else:
                clusters.append([dp])
        conflict = F.is_single_value(field_id) and len(clusters) > 1
        for cluster in clusters:
            sites = {site_of(_get(dp, "source_url")) for dp in cluster} - {""}
            for dp in cluster:
                official = _same_site(_get(dp, "source_url"), website) or _get(dp, "domain_status") == "trusted"
                if official:
                    confidence = "high"
                elif not _get(dp, "source_url"):
                    confidence = "low"
                else:
                    confidence = "medium"
                if len(sites) >= 2 and confidence != "high":
                    confidence = "high" if confidence == "medium" else "medium"
                result[id(dp)] = {"confidence": confidence, "conflict": conflict}

    out = []
    for dp, ok in staged:
        out.append(_set(dp, **result[id(dp)]) if ok else _set(dp, confidence="low", conflict=False))
    return out


def unused_reasons(points: list) -> list[dict]:
    """Points that are kept for the reviewer but not used in the report: [{field_id, source_url, reason}] with
    reason "blocked site" or "rejected citation"."""
    out = []
    for dp in points:
        if _get(dp, "citation") == "rejected":
            reason = "rejected citation"
        elif _get(dp, "domain_status") == "blocked":
            reason = "blocked site"
        else:
            continue
        out.append({"field_id": _get(dp, "field_id"), "source_url": _get(dp, "source_url"), "reason": reason})
    return out


def review(job, feedback: Optional[str] = None):
    """Engine step: job.data_points with domain_status, confidence and conflict filled. Nothing is removed."""
    return review_points(list(job.data_points), getattr(job, "website", None), feedback)
