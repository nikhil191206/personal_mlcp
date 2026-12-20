"""The source registry: trusted and blocked website families. Owner: Ragini.

A person confirming a citation (CP3) trusts that site family; rejecting it blocks the family. A site that the
Version 1 source register refuses (robots, terms, blocked) stays blocked whatever anyone clicks. Saved at
v2/registry.json.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional
from urllib.parse import urlsplit

from atlas.models import utc_now_iso
from atlas.scout.discover import registered_domain
from atlas.v2.store import Backend, MemoryBackend, VolumeBackend

REGISTRY_PATH = "v2/registry.json"


def family(url: str) -> str:
    """example.com for https://www.news.example.com/x"""
    host = urlsplit(url).hostname if "://" in (url or "") else (url or "")
    return registered_domain(host or "")


def v1_refused_families() -> set[str]:
    """Site families the Version 1 register does not allow (not working, or blocked)."""
    from atlas.compliance import load_register
    out = set()
    for s in load_register():
        if s.vetting_status != "working" or s.status == "blocked":
            out.add(family(s.url))
    return out


class Registry:
    def __init__(self, backend: Optional[Backend] = None, refused: Optional[Callable[[], set[str]]] = None) -> None:
        self.backend: Backend = backend or MemoryBackend()
        self._refused_fn = refused or v1_refused_families
        self._refused: Optional[set[str]] = None
        self._lock = threading.Lock()

    def refused(self) -> set[str]:
        if self._refused is None:
            self._refused = set(self._refused_fn())
        return self._refused

    def _load(self) -> dict:
        data = self.backend.read(REGISTRY_PATH) or {}
        return {"trusted": dict(data.get("trusted", {})), "blocked": dict(data.get("blocked", {}))}

    def status(self, url: str) -> str:
        fam = family(url)
        if not fam:
            return "new"
        if fam in self.refused():
            return "blocked"
        data = self._load()
        if fam in data["blocked"]:
            return "blocked"
        return "trusted" if fam in data["trusted"] else "new"

    def _set(self, url: str, kind: str, by: str) -> str:
        fam = family(url)
        if not fam:
            raise ValueError("not a web address")
        with self._lock:
            data = self._load()
            other = "blocked" if kind == "trusted" else "trusted"
            data[other].pop(fam, None)
            data[kind][fam] = {"by": by, "at": utc_now_iso()}
            self.backend.write(REGISTRY_PATH, data)
        return self.status(url)

    def confirm(self, url: str, by: str = "reviewer") -> str:
        """Trust the family. Returns the resulting status ("blocked" when Version 1 refuses the site)."""
        return self._set(url, "trusted", by)

    def reject(self, url: str, by: str = "reviewer") -> str:
        return self._set(url, "blocked", by)

    def snapshot(self) -> dict:
        data = self._load()
        return {"trusted": sorted(data["trusted"]), "blocked": sorted(data["blocked"]),
                "refused_by_version_1": sorted(self.refused())}


_default: Optional[Registry] = None


def default_registry() -> Registry:
    global _default
    if _default is None:
        _default = Registry(VolumeBackend())
    return _default


def set_default(registry: Optional[Registry]) -> None:
    global _default
    _default = registry


def status(url: str) -> str:
    """trusted, new or blocked for one address (used by atlas/v2/review.py)."""
    return default_registry().status(url)
