"""Assessment for Version 2: draft answers for the Atlas Copco blocks, and the TRL with its evidence.

Owner: Sachi (sachi.md Task 5). Engine contract (00_PARENT.md 4.3):

    assess(job, feedback=None) -> Assessment(answers{field_id: text}, trl?, trl_reason, is_draft=True)

Everything comes from the job's data points only: no model is used until one is approved (parent rule 4), and
nothing is invented (rule 2). An answer with no data behind it is "to complete".

TRL rules come from config/v2/trl.yaml (Parth). For each level, from 9 down to 1:
    - evidence = data points whose quote contains one of the level's suggestive_keywords and none of its
      negative_keywords; rejected citations and blocked sites never count;
    - the level passes when the evidence comes from at least min_sources different sites, and, where
      needs_independent_source is true, at least one of them is not the company's own website;
    - the highest passing level is the TRL. No passing level means trl = None ("not enough evidence means no
      TRL"), and trl_reason says so.
min_sources, needs_independent_source and negative_keywords are read from each level when present; until the
YAML has them the defaults below apply (1 site and no independent source for levels 1 to 6, 2 sites with one
independent for 7 to 9). Keyword matching is case-insensitive on whole words.

Reviewer feedback after a CP3 rejection: "drop/ignore <site>" removes that site's points from the evidence.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import yaml

from atlas.v2 import fields as F
from atlas.v2.extract import _same_site
from atlas.v2.review import _get, dropped_sites, normalise_value, site_of

ROOT = Path(__file__).resolve().parents[2]
TRL_RULES = ROOT / "config" / "v2" / "trl.yaml"
DEFAULT_MIN_SOURCES = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2}
DEFAULT_INDEPENDENT = {lvl: lvl >= 7 for lvl in range(1, 10)}
QUOTE_IN_REASON = 120


class TrlRulesError(RuntimeError):
    """config/v2/trl.yaml is missing or not in the expected shape."""


def load_trl_rules(path: Optional[Path] = None) -> dict[int, dict]:
    """{level: rules} from the TRL YAML. Raises TrlRulesError with the file name on any problem."""
    path = Path(path or TRL_RULES)
    if not path.exists():
        raise TrlRulesError(f"{path} not found. config/v2/trl.yaml is Parth's file; merge it before running assess.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise TrlRulesError(f"{path} is not valid YAML: {exc}") from exc
    levels = data.get("levels")
    if not isinstance(levels, list):
        raise TrlRulesError(f"{path} has no 'levels' list")
    out: dict[int, dict] = {}
    for entry in levels:
        level = entry.get("level")
        if level not in range(1, 10) or level in out:
            raise TrlRulesError(f"{path}: bad or repeated level {level!r}")
        if not entry.get("suggestive_keywords"):
            raise TrlRulesError(f"{path}: level {level} has no suggestive_keywords")
        out[level] = {
            "meaning": entry.get("official_meaning", ""),
            "keywords": [k.lower() for k in entry["suggestive_keywords"]],
            "negative": [k.lower() for k in entry.get("negative_keywords") or []],
            "min_sources": int(entry.get("min_sources") or DEFAULT_MIN_SOURCES[level]),
            "independent": bool(entry.get("needs_independent_source", DEFAULT_INDEPENDENT[level])),
        }
    if set(out) != set(range(1, 10)):
        raise TrlRulesError(f"{path}: levels must be 1 to 9, found {sorted(out)}")
    return out


def _has_phrase(phrases: list[str], text: str) -> Optional[str]:
    low = text.lower()
    for p in phrases:
        if re.search(r"(?<![\w-])" + re.escape(p) + r"(?![\w-])", low):
            return p
    return None


def usable_evidence(points: list, feedback: Optional[str] = None) -> list:
    drop = dropped_sites(feedback)
    return [dp for dp in points
            if _get(dp, "quote") and _get(dp, "citation") != "rejected" and _get(dp, "domain_status") != "blocked"
            and site_of(_get(dp, "source_url")) not in drop]


def score_trl(points: list, website: Optional[str], rules: dict[int, dict]) -> tuple[Optional[int], str]:
    """(trl or None, trl_reason) from the data points' quotes."""
    for level in range(9, 0, -1):
        rule = rules[level]
        evidence = [dp for dp in points
                    if _has_phrase(rule["keywords"], _get(dp, "quote")) and not _has_phrase(rule["negative"], _get(dp, "quote"))]
        sites = {site_of(_get(dp, "source_url")) for dp in evidence}
        independent = [dp for dp in evidence if not _same_site(_get(dp, "source_url"), website)]
        if len(sites) < rule["min_sources"] or (rule["independent"] and not independent):
            continue
        shown = evidence[:2]
        cites = "; ".join(f"\"{_get(dp, 'quote')[:QUOTE_IN_REASON]}\" ({_get(dp, 'source_url')})" for dp in shown)
        return level, (f"TRL {level} ({rule['meaning']}): {len(evidence)} data point(s) from {len(sites)} site(s) "
                       f"match this level. Evidence: {cites}")
    return None, ("No TRL: no data point shows the evidence any TRL level needs (see config/v2/trl.yaml). "
                  f"TRL is {F.TO_COMPLETE} until sources show it.")


def _facts(points: list, field_id: str, limit: int = 3) -> list[tuple[str, str]]:
    """(value, source link) pairs of one field, each value once, best sources first (the company's website last
    is not assumed: the order of the points is kept)."""
    seen, out = set(), []
    for dp in points:
        if _get(dp, "field_id") == field_id and _get(dp, "value"):
            key = normalise_value(_get(dp, "value"))
            if key not in seen:
                seen.add(key)
                out.append((str(_get(dp, "value")), str(_get(dp, "source_url") or "")))
    return out[:limit]


def _values(points: list, field_id: str) -> list[str]:
    return [value for value, _ in _facts(points, field_id, limit=99)]


def _with_links(facts: list[tuple[str, str]]) -> str:
    return "; ".join(f"{value} ({url})" if url else value for value, url in facts)


DRAFT = "Draft: "


def trl_sources(points: list, level: Optional[int], rules: dict[int, dict]) -> list[str]:
    """Addresses of the data points that match a TRL level's keywords, each once."""
    if level is None:
        return []
    rule = rules[level]
    urls: list[str] = []
    for dp in points:
        quote = _get(dp, "quote")
        if _has_phrase(rule["keywords"], quote) and not _has_phrase(rule["negative"], quote):
            url = _get(dp, "source_url")
            if url and url not in urls:
                urls.append(url)
    return urls


def draft_answers(points: list, trl: Optional[int], trl_meaning: str = "",
                  trl_urls: Optional[list[str]] = None) -> dict[str, str]:
    """Draft text for every assessment and value field, from data points only; the rest is to complete.
    Without an approved model only plain restatements of collected facts are possible. Every written answer starts
    with "Draft:" and names the links its facts come from; Atlas Copco decides who writes the final answer."""
    answers = {f.field_id: F.TO_COMPLETE for f in F.FIELDS if f.filled_by == "assessment"}
    parts = []
    for fid, label in (("efficiency", "efficiency"), ("lifetime", "lifetime"),
                       ("operating_conditions", "operating range"), ("maintenance", "maintenance")):
        facts = _facts(points, fid)
        if facts:
            parts.append(f"{label} {_with_links(facts)}")
    if parts:
        answers["advantages"] = (DRAFT + "the sources state " + "; ".join(parts) +
                                 ". These are the company's own figures. Atlas Copco has to judge if they are an advantage.")
    if trl is not None:
        where = f" Evidence: {', '.join(trl_urls[:3])}." if trl_urls else ""
        answers["maturity"] = (DRAFT + f"TRL {trl} ({trl_meaning}).{where} The TRL reason has the quotes. "
                               "Atlas Copco has to confirm the level.")
    looking = _facts(points, "looking_for")
    if looking:
        answers["collaboration_view"] = (DRAFT + "the company says it is looking for " + _with_links(looking) +
                                         ". Atlas Copco has to judge what this means for a collaboration.")
    return answers


def assess_parts(points: list, website: Optional[str] = None, feedback: Optional[str] = None,
                 rules_path: Optional[Path] = None) -> dict:
    rules = load_trl_rules(rules_path)
    evidence = usable_evidence(points, feedback)
    trl, reason = score_trl(evidence, website, rules)
    meaning = rules[trl]["meaning"] if trl else ""
    answers = draft_answers(evidence, trl, meaning, trl_sources(evidence, trl, rules))
    return {"answers": answers, "trl": trl, "trl_reason": reason, "is_draft": True}


def assess(job, feedback: Optional[str] = None):
    """Engine step: the draft Assessment for the job, always is_draft = True."""
    from atlas.v2.models import Assessment
    return Assessment(**assess_parts(list(job.data_points), getattr(job, "website", None), feedback))
