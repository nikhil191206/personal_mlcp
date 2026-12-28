"""Page reader: fills Document.text so the extract step can find a quote word for word. Owner: Ragini.

Every page goes through the Compliance Gate (robots.txt, a polite wait per site, redirects checked). A blocked site family
is skipped. The text stays in memory only: Document.text is never saved. Only HTML pages are read. For a company's own
website a few pages (about, company, contact) are added as extra documents.
"""
from __future__ import annotations

import logging
import re
from typing import Callable, Optional
from urllib.parse import urlsplit

from atlas.models import make_item_id, utc_now_iso
from atlas.v2.models import Document
from atlas.v2.registry import Registry, default_registry, family

log = logging.getLogger(__name__)
MAX_DOCS = 10          # pages read per job
OWN_SITE_PAGES = 3     # extra pages from the company's own website
WORKERS = 4            # sites read at the same time
MAX_CHARS = 120_000    # text kept per page
_SKIP = {"script", "style", "noscript", "nav", "footer", "header", "form", "svg"}


BLOCKS = {"p", "div", "li", "ul", "ol", "tr", "table", "section", "article", "main", "aside", "h1", "h2", "h3", "h4", "h5",
          "h6", "blockquote", "pre", "br", "dd", "dt", "figcaption"}


def page_text(body: bytes) -> str:
    """Visible text of an HTML page; empty when it is not HTML. Each block of the page (paragraph, heading, list item)
    starts on its own line, so the extract step can tell where one sentence ends and the next block begins."""
    from atlas import htmlmeta
    doc = htmlmeta.parse(body)
    if doc is None:
        return ""
    for el in list(doc.iter()):
        if isinstance(el.tag, str) and el.tag in _SKIP and el.getparent() is not None:
            el.getparent().remove(el)
    for el in doc.iter():
        if isinstance(el.tag, str) and el.tag in BLOCKS:
            el.text = "\n" + (el.text or "")
            el.tail = "\n" + (el.tail or "")
    lines = (re.sub(r"[ \t\r\f\v\xa0]+", " ", ln).strip() for ln in "".join(doc.itertext()).split("\n"))
    return "\n".join(ln for ln in lines if ln)[:MAX_CHARS]



WHY = {
    "robots_disallow": "does not allow automatic reading (robots.txt)",
    "robots_unreachable": "could not be checked (robots.txt did not answer)",
}


def _say(host: str, why: str) -> str:
    return f"{host}: {why}"


def _read_site(host: str, docs: list[Document], registry: Registry, gate, own_pages: int) -> tuple[list[Document], list[str]]:
    """Read the documents of ONE site, one after the other (the polite wait is per site). Returns (extra own-site
    pages, notices in plain words)."""
    from atlas import htmlmeta
    from atlas.profile import subpages
    from atlas.scout.discover import BudgetExhausted, GatedFetcher, RateLimited, probe_source

    notices: list[str] = []
    extra: list[Document] = []
    seen = {d.url for d in docs}
    shown = (urlsplit(docs[0].url).hostname or host).removeprefix("www.")  # the name the reviewer knows
    fetcher = GatedFetcher(gate, probe_source(docs[0].url, host, "competitor"), budget=len(docs) + own_pages + 3)

    def fetch(url: str):
        try:
            page = fetcher.get(url)
        except RateLimited:
            notices.append(_say(shown, "asked us to slow down, so the rest of its pages were not read"))
            raise
        except BudgetExhausted:
            raise
        if page is None:
            why = fetcher.refusal or "nothing came back"
            notices.append(_say(shown, WHY.get(why, f"page not read ({why})")))
        elif page.status != 200:
            notices.append(_say(shown, f"page not read (answer {page.status})"))
            return None
        elif "html" not in page.content_type:
            notices.append(_say(shown, "a file that is not a web page was skipped"))
            return None
        return page

    try:
        for d in docs:
            if registry.status(d.url) == "blocked":
                continue
            page = fetch(d.url)
            if page is None or page.status != 200 or "html" not in page.content_type:
                continue
            d.text = page_text(page.body)
            if d.channel == "own_site":
                tree = htmlmeta.parse(page.body)
                for url in (subpages(tree, page.url, own_pages) if tree is not None else []):
                    if url in seen or family(url) != family(d.url) or registry.status(url) == "blocked":
                        continue
                    seen.add(url)
                    sub = fetch(url)
                    if sub is None or sub.status != 200 or "html" not in sub.content_type:
                        continue
                    extra.append(Document(doc_id=make_item_id(url), url=url, title=f"{d.title} page"[:200],
                                          channel="own_site", retrieved_at=utc_now_iso(), text=page_text(sub.body)))
    except (RateLimited, BudgetExhausted) as exc:
        log.warning("page reader stopped for %s: %s", host, exc)
    return extra, list(dict.fromkeys(notices))


def read_pages(docs: list[Document], registry: Optional[Registry] = None, *, gate=None, max_docs: int = MAX_DOCS,
               notices: Optional[list[str]] = None, workers: int = WORKERS,
               own_pages: int = OWN_SITE_PAGES) -> list[Document]:
    """Read the text of up to max_docs documents (in place) and return the list, own-site extras included.
    Different sites are read at the same time; one site is read one page after the other, with the polite wait.
    A page that cannot be read keeps text "" and a plain-words line is added to `notices`."""
    from concurrent.futures import ThreadPoolExecutor
    from atlas.compliance import ComplianceGate, load_register
    from atlas.scout.discover import registered_domain

    registry = registry or default_registry()
    gate = gate or ComplianceGate(load_register())
    groups: dict[str, list[Document]] = {}
    for d in docs[:max_docs]:
        groups.setdefault(registered_domain(d.url), []).append(d)
    if not groups:
        return docs
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(groups)))) as pool:
        results = list(pool.map(lambda kv: _read_site(kv[0], kv[1], registry, gate, own_pages), groups.items()))
    extra = [d for ex, _ in results for d in ex]
    if notices is not None:
        notices.extend(n for _, ns in results for n in ns)
    return docs + extra
