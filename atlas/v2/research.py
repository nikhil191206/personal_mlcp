"""Research step: find documents about one startup. Owner: Ragini.

Reuses Version 1: stored items, SEC filings, news mentions (atlas.company_scout.scout_company), the company's own
website address (listed only when the register allows it), and optional Firecrawl search. Every address goes through the Compliance Gate, and a site
family that is blocked in the registry never becomes a document. Paid databases, internal documents and LinkedIn
are not used: they need Atlas Copco's permission. Patents are a placeholder until an allowed source is chosen.
Page text is read by atlas/v2/reader.py, kept in memory only and never saved.
"""
from __future__ import annotations

from typing import Callable, Optional
from urllib.parse import urlsplit

from atlas.models import utc_now_iso
from atlas.v2.models import Document, Job
from atlas.v2.profile import Profile, load_profile
from atlas.v2.registry import Registry, default_registry, family
from atlas.models import make_item_id


def _doc(url: str, title: str, channel: str, published: Optional[str] = None, retrieved: Optional[str] = None) -> Document:
    return Document(doc_id=make_item_id(url), url=url, title=(title or "")[:200], channel=channel,
                    published_at=published, retrieved_at=retrieved or utc_now_iso())


def _scout(job: Job, profile: Profile) -> dict:
    """Version 1 does the reading. Returns {"items": [Item], "filings": [hit], "mentions": [hit], "website": str|None,
    "refused_hosts": set}."""
    from atlas import review, storage
    from atlas.compliance import ComplianceGate, load_register
    from atlas.company_scout import scout_company
    from atlas.models import OutputEnvelope
    from atlas.profile import register_refusal
    from atlas.scout.settings_store import load_settings

    names = sorted((n for n in storage.list_dir("output") if n.startswith("poc_")), reverse=True)[:3]
    envelopes = [OutputEnvelope.model_validate(storage.read_json(f"output/{n}")) for n in names]
    register = load_register()
    gate = ComplianceGate(register)
    network = profile.channels.get("sec_edgar", True) or profile.channels.get("news_mentions", True)
    result, _ = scout_company(job.company, envelopes, load_settings(), register, gate, review.load_fact_decisions(),
                              network=network, profile=False)
    website = job.website or result.profile.website
    refused = register_refusal(website, register) if website else None  # a refused site is never listed or opened
    hosts = {family(s.url) for s in register if s.vetting_status != "working" or s.status == "blocked"}
    return {"items": result.items, "filings": result.filings.hits, "mentions": result.mentions.hits,
            "website": None if refused else website, "refused_hosts": hosts}


def _search(job: Job, profile: Profile, refused: set[str]) -> list[Document]:
    from atlas.scout import search_provider
    key = search_provider.api_key()
    if not key or profile.search_calls_per_job <= 0:
        return []
    queries = (job.plan.queries if job.plan else [job.company])[:profile.search_calls_per_job]
    docs = []
    for q in queries:
        try:
            for r in search_provider.firecrawl_search(q, key, limit=profile.search_results_per_call):
                if family(r["url"]) not in refused:
                    docs.append(_doc(r["url"], r.get("title") or "", "search"))
        except Exception:
            continue
    return docs


PLAN_NAMES = {"company_website": "own_site", "gdelt": "news_mentions", "sec_edgar": "sec_edgar",
              "trade_rss_feeds": "stored_items", "web_search": "search"}


def _channels_for(job: Job, profile: Profile) -> dict[str, bool]:
    """Profile switches, narrowed by the channels the reviewer left in the plan at CP1."""
    ch = dict(profile.channels)
    wanted = {PLAN_NAMES.get(c, c) for c in (job.plan.channels if job.plan else [])}
    if wanted:
        ch = {k: bool(v) and k in wanted for k, v in ch.items()}
        for k in wanted:
            ch.setdefault(k, False)
    return ch


CHANNEL_NAMES = {"stored_items": "stored items", "sec_edgar": "SEC filings", "news_mentions": "news mentions",
                 "own_site": "the company website", "search": "web search"}


def _empty_channels(job: Job, ch: dict, docs: list[Document], found: dict) -> list[str]:
    """A plain sentence for every channel that was switched on and gave nothing, so an empty list is explained."""
    got = {d.channel for d in docs}
    out = []
    for key, name in CHANNEL_NAMES.items():
        if not ch.get(key, False) or key in got:
            continue
        if key == "own_site":
            out.append("The company website was not listed: " + ("no website address was given and none was found."
                       if not (job.website or found.get("website")) else "the source register does not allow this website."))
        else:
            out.append(f"No pages came from {name}.")
    return out


def collect(job: Job, feedback: Optional[str] = None, *, scout: Optional[Callable] = None,
            registry: Optional[Registry] = None, profile: Optional[Profile] = None,
            search: Optional[Callable] = None, reader: Optional[Callable] = None) -> list[Document]:
    profile = profile or load_profile()
    registry = registry or default_registry()
    found = (scout or _scout)(job, profile)
    ch = _channels_for(job, profile)
    docs: list[Document] = []
    if ch.get("stored_items", True):
        for i in found["items"]:
            docs.append(_doc(i.source_url, i.title or "", i.source_id or "news", i.published_at, i.collected_at))
    if ch.get("sec_edgar", True):
        docs += [_doc(h.url, h.title, "sec_edgar", h.date) for h in found["filings"]]
    if ch.get("news_mentions", True):
        docs += [_doc(h.url, h.title, "news_mentions", h.date) for h in found["mentions"]]
    if ch.get("own_site", True) and found.get("website"):
        docs.append(_doc(found["website"], f"{job.company} website", "own_site"))
    if ch.get("search", False):
        docs += (search or _search)(job, profile, found.get("refused_hosts", set()))
    unique: dict[str, Document] = {}
    for d in docs:
        host = urlsplit(d.url).hostname
        if host and d.url not in unique and registry.status(d.url) != "blocked":
            unique[d.url] = d
    docs = list(unique.values())
    if reader is None and scout is None:  # real run: read the pages (tests pass their own reader or none)
        from atlas.v2.reader import read_pages
        job.notices = _empty_channels(job, ch, docs, found)
        reader = lambda d: read_pages(d, registry, notices=job.notices, max_docs=profile.max_documents,
                                      own_pages=max(0, profile.max_pages_per_domain - 1))  # noqa: E731
    return reader(docs) if reader else docs
