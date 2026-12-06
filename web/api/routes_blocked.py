"""Website routes for the Blocked screen (stage 4, task P5). Owner: Parth.

Exports `routes` (a list of Starlette Route). web/api/server.py includes it behind Guard middleware.
  GET  /api/blocked               latest run's blocked/<run_id>/*.json reports merged with reviews
  GET  /api/blocked/{run_id}      blocked reports for a specific run merged with reviews
  POST /api/blocked/review        body {"story_id", "status", "by"}; validates & saves to settings/blocked_reviews.json
"""
from __future__ import annotations

import re
from typing import Any, Optional

from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from atlas.models import BlockedReport, OutputEnvelope

RUN_ID_RE = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")
RUN_DIR_RE = re.compile(r"^([0-9]{8}T[0-9]{6}Z)/?$")
OUT_FILE_RE = re.compile(r"^poc_([0-9]{8}T[0-9]{6}Z)\.json$")
STORY_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
REVIEW_STATUSES = {"correct", "wrong", "unsure"}


def _error(message: str, exc: Exception | None = None, status: int = 500) -> JSONResponse:
    detail = f"{type(exc).__name__}: {exc}" if exc else ""
    return JSONResponse({"error": message, "detail": detail}, status_code=status)


def _is_not_found(exc: Exception) -> bool:
    return "NotFound" in type(exc).__name__ or "not exist" in str(exc).lower()


# ----- small seams for offline testing -----

def _store():
    from atlas import storage
    return storage


def _load_reviews() -> dict[str, dict]:
    from atlas import review
    return review.load_blocked_reviews()


def _save_review(story_id: str, status: str, by: str) -> None:
    from atlas import review
    review.save_blocked_review(story_id, status, by)


# ----- helpers -----

def _list_dir_safe(store: Any, path: str) -> list[str]:
    try:
        return store.list_dir(path)
    except Exception as exc:
        if _is_not_found(exc):
            return []
        raise


def _latest_run_id(store: Any) -> Optional[str]:
    blocked_runs = sorted(
        (m.group(1) for n in _list_dir_safe(store, "blocked") if (m := RUN_DIR_RE.match(n))),
        reverse=True,
    )
    if blocked_runs:
        return blocked_runs[0]
    output_runs = sorted(
        (m.group(1) for n in _list_dir_safe(store, "output") if (m := OUT_FILE_RE.match(n.rstrip("/")))),
        reverse=True,
    )
    return output_runs[0] if output_runs else None


def _facts_for_run(store: Any, run_id: str, needed_ids: set[str]) -> dict[str, dict]:
    if not needed_ids:
        return {}
    out_path = f"output/poc_{run_id}.json"
    try:
        if not store.exists(out_path):
            return {}
        raw = store.read_json(out_path)
        env = OutputEnvelope.model_validate(raw)
    except Exception:
        return {}
    facts: dict[str, dict] = {}
    for item in env.items:
        if item.id in needed_ids:
            facts[item.id] = {
                "id": item.id,
                "title": item.title,
                "key_facts": list(item.key_facts),
                "source_name": item.source_name,
                "source_url": item.source_url,
                "published_at": item.published_at,
                "evidence_grade": item.evidence_grade,
            }
    return facts


def _load_run_payload(run_id: Optional[str], *, require_existing: bool) -> tuple[Optional[dict], Optional[JSONResponse]]:
    store = _store()
    target_run = run_id or _latest_run_id(store)
    if target_run is None:
        return {"run_id": None, "companies": [], "reviews": {}, "facts_by_item": {}}, None

    entries = sorted(n for n in _list_dir_safe(store, f"blocked/{target_run}") if n.endswith(".json"))
    if require_existing and not entries:
        out_exists = False
        try:
            out_exists = bool(store.exists(f"output/poc_{target_run}.json"))
        except Exception:
            out_exists = False
        if not out_exists:
            return None, _error(f"Run {target_run} was not found.", status=404)

    reviews = _load_reviews()
    companies: list[dict] = []
    needed_item_ids: set[str] = set()
    for name in entries:
        raw_report = store.read_json(f"blocked/{target_run}/{name}")
        report = BlockedReport.model_validate(raw_report)
        dumped = report.model_dump(mode="json")
        for story in dumped.get("stories", []):
            sid = story.get("story_id")
            if sid in reviews:
                story["review"] = reviews[sid]
            for iid in story.get("item_ids") or []:
                needed_item_ids.add(iid)
        companies.append(dumped)

    companies.sort(key=lambda c: (c.get("company") or "").lower())
    facts_by_item = _facts_for_run(store, target_run, needed_item_ids)
    return {
        "run_id": target_run,
        "companies": companies,
        "reviews": reviews,
        "facts_by_item": facts_by_item,
    }, None


# ----- handlers -----

async def blocked_latest(_: Request) -> JSONResponse:
    try:
        payload, err = _load_run_payload(None, require_existing=False)
    except ValidationError as exc:
        return _error("The saved blocked-website report does not match the data contract.", exc)
    except Exception as exc:
        return _error("The blocked-website reports could not be read.", exc)
    return err or JSONResponse(payload)


async def blocked_run(request: Request) -> JSONResponse:
    run_id = request.path_params["run_id"]
    if not RUN_ID_RE.fullmatch(run_id):
        return _error("Not a run id.", status=400)
    try:
        payload, err = _load_run_payload(run_id, require_existing=True)
    except ValidationError as exc:
        return _error(f"The blocked-website report for {run_id} does not match the data contract.", exc)
    except Exception as exc:
        return _error(f"The blocked-website reports for {run_id} could not be read.", exc)
    return err or JSONResponse(payload)


async def blocked_review(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except ValueError:
        return _error("Send a JSON body with story_id, status and by.", status=400)
    if not isinstance(body, dict):
        return _error("Send a JSON object with story_id, status and by.", status=400)

    story_id = str(body.get("story_id") or "").strip()
    status = str(body.get("status") or "").strip()
    by = str(body.get("by") or "").strip()

    if not STORY_ID_RE.fullmatch(story_id):
        return _error("Invalid or missing story_id.", status=400)
    if status not in REVIEW_STATUSES:
        return _error("Status must be one of: correct, wrong, unsure.", status=400)
    if not by or len(by) > 80:
        return _error("Enter your name (1 to 80 characters) before saving a review.", status=400)

    try:
        _save_review(story_id, status, by)
        saved = _load_reviews().get(story_id) or {"status": status, "by": by, "at": None}
    except ValueError as exc:
        return _error("Invalid review input.", exc, status=400)
    except Exception as exc:
        return _error("The review could not be saved.", exc)

    return JSONResponse({"saved": True, "story_id": story_id, "review": saved})


routes = [
    Route("/api/blocked", blocked_latest, methods=["GET"]),
    Route("/api/blocked/review", blocked_review, methods=["POST"]),
    Route("/api/blocked/{run_id}", blocked_run, methods=["GET"]),
]
