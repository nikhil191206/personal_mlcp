"""Website routes for "Find more sources" (stage 4, task R5). Owner: Ragini.

Exports `routes` (a list of Starlette Route). web/api/server.py (owner: Parth) includes it with one line.
  GET  /api/search/credits     credits used and left this month, the per-run cap, and the cost of one "find"
  POST /api/sources/find       body {"confirm": true}; starts a search in the background; refuses if it would pass a cap
  GET  /api/sources/shortlist  {"state": "idle|running|failed", "shortlist": {...} | null, "error": ...}
  POST /api/sources/add        body {"candidate_id", "by"}; idempotent
The search key is never returned. Errors are plain sentences, the same shape as the other routes.
"""
from __future__ import annotations

import threading
from typing import Any

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

try:
    from web.api import ttl
except ImportError:  # loaded on its own in a test
    ttl = None


def _keep(key: str, seconds: float, fn):
    return ttl.cached(key, seconds, fn) if ttl else fn()


def _forget() -> None:
    if ttl:
        ttl.clear("search:")

_lock = threading.Lock()
_job: dict[str, Any] = {"state": "idle", "error": None}


def _error(message: str, exc: Exception | None = None, status: int = 500) -> JSONResponse:
    detail = f"{type(exc).__name__}: {exc}" if exc else ""
    return JSONResponse({"error": message, "detail": detail}, status_code=status)


# ----- small seams, replaced in tests -----

def _settings():
    from atlas.scout import settings_store
    return settings_store.load_settings()


def _client(settings):
    from atlas.scout.search import SearchClient
    return SearchClient(per_run_cap=settings.search_credits_per_run, per_month_cap=settings.search_credits_per_month)


def _key_is_set() -> bool:
    from atlas.scout import search_provider
    return bool(search_provider.api_key())


def _store():
    from atlas.scout.find_sources import _Store
    return _Store()


def _run_find(settings, client) -> dict:
    from atlas.compliance import ComplianceGate, load_register
    from atlas.scout import find_sources, settings_store
    from atlas.scout.discover import registered_domain

    register = load_register()
    known = {registered_domain(s.url) for s in register}
    known |= {registered_domain(s.feed_url) for s in register if s.feed_url}
    known |= {c.domain for c in settings_store.load_candidates()}
    known |= {d.get("domain") for d in (_store().read_json_or_none(find_sources.SHORTLIST_PATH) or {}).get("candidates", [])}
    gate = ComplianceGate(register)
    names = [s.name for s in register if s.type == "competitor"]
    return find_sources.find_sources(settings, gate, client, {d for d in known if d}, max_valid=3, register_names=names)


# ----- handlers -----

def credits(_: Request) -> JSONResponse:
    return _keep("search:credits", 60, _credits)


def _credits() -> JSONResponse:
    try:
        settings = _settings()
        client = _client(settings)
        cost = client.estimate(settings.find_sources_queries)
        return JSONResponse({
            "used_this_month": client.credits_used_this_month(), "left_this_month": client.credits_left_this_month(),
            "per_month_cap": settings.search_credits_per_month, "per_run_cap": settings.search_credits_per_run,
            "find_cost": cost, "search_enabled": settings.search_enabled, "key_set": _key_is_set(),
            "can_find": settings.search_enabled and _key_is_set() and cost <= settings.search_credits_per_run
                        and cost <= client.credits_left_this_month()})
    except Exception as exc:
        return _error("The search credits could not be read.", exc)


def _work(settings, client) -> None:
    try:
        _run_find(settings, client)
        _forget()
        with _lock:
            _job.update(state="idle", error=None)
    except Exception as exc:  # shown on the screen as a plain message
        with _lock:
            _job.update(state="failed", error=f"The search stopped: {type(exc).__name__}")


async def find(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if body.get("confirm") is not True:
        return _error("Please confirm the credit cost first.", status=400)
    try:
        settings = _settings()
        client = _client(settings)
    except Exception as exc:
        return _error("The settings could not be read.", exc)
    if not settings.search_enabled:
        return _error("Searching is switched off in the settings.", status=409)
    if not _key_is_set():
        return _error("No search key is set. Ask the team to add it to .env.", status=409)
    cost = client.estimate(settings.find_sources_queries)
    if cost > settings.search_credits_per_run or cost > client.credits_left_this_month():
        return _error(f"This would use about {cost} credits, which is more than the limit allows.", status=409)
    with _lock:
        if _job["state"] == "running":
            return JSONResponse({"started": False, "state": "running"}, status_code=202)
        _job.update(state="running", error=None)
    threading.Thread(target=_work, args=(settings, client), daemon=True).start()
    return JSONResponse({"started": True, "state": "running", "estimate": cost}, status_code=202)


def read_saved_shortlist():
    from atlas.scout import find_sources
    return _store().read_json_or_none(find_sources.SHORTLIST_PATH)


def shortlist(_: Request) -> JSONResponse:
    try:
        from atlas.scout import find_sources
        saved = _keep("search:shortlist", 30, read_saved_shortlist)
    except Exception as exc:
        return _error("The saved suggestions could not be read.", exc)
    with _lock:
        state, err = _job["state"], _job["error"]
    return JSONResponse({"state": state, "error": err, "shortlist": saved})


async def add(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except ValueError:
        body = {}
    cid, by = str(body.get("candidate_id") or "").strip(), str(body.get("by") or "").strip()
    if not cid or not by:
        return _error("Choose a website and enter your name.", status=400)
    try:
        from atlas.scout import find_sources
        find_sources.add_to_sources(cid, by)
        _forget()
        if ttl:
            ttl.clear("sources")
    except KeyError:
        return _error("That website is no longer on the suggestions list.", status=404)
    except Exception as exc:
        return _error("It could not be added.", exc)
    return JSONResponse({"added": True, "candidate_id": cid, "note": "It will be used from the next run."})


routes = [
    Route("/api/search/credits", credits, methods=["GET"]),
    Route("/api/sources/find", find, methods=["POST"]),
    Route("/api/sources/shortlist", shortlist, methods=["GET"]),
    Route("/api/sources/add", add, methods=["POST"]),
]
