"""Website routes for Version 2 (scout one startup, four checkpoints). Owner: Ragini.

Exports `routes` (a list of Starlette Route). web/api/server.py includes it with one line.
  POST /api/v2/jobs                     {company, website?, focus?}            -> the job (it starts at once)
  POST /api/v2/jobs/batch               {text} or {companies: [...]}, focus?    -> {created, skipped}
  GET  /api/v2/jobs                     -> {jobs: [...], reminders: [job ids waiting longer than the reminder time]}
  GET  /api/v2/jobs/{job_id}            -> the job
  POST /api/v2/jobs/{job_id}/decision   {checkpoint, action, feedback?, edits?, by?} -> the job
  POST /api/v2/jobs/{job_id}/retry      -> the job (only for a failed job)
  POST /api/v2/jobs/{job_id}/report/{fmt}  -> the file (pptx, pdf or docx; 501 until the report export is built)
  GET  /api/v2/registry                 -> {trusted, blocked, refused_by_version_1}
Errors are plain sentences in {"error", "detail"}, like the other routes.
"""
from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

try:
    from web.api import ttl
except ImportError:  # loaded on its own in a test
    ttl = None

MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}


def _error(message: str, exc: Exception | None = None, status: int = 500) -> JSONResponse:
    return JSONResponse({"error": message, "detail": f"{type(exc).__name__}: {exc}" if exc else ""}, status_code=status)


def _engine():  # a seam, replaced in tests
    from atlas.v2.engine import default_engine
    return default_engine()


def _dump(job) -> dict:
    return job.model_dump(mode="json")


async def _json(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:
        raise ValueError("The request was not valid JSON.")
    if not isinstance(body, dict):
        raise ValueError("The request must be a JSON object.")
    return body


async def _guarded(fn, request: Request):
    from atlas.v2.engine import EngineError
    try:
        out = await fn(request)
        if ttl and request.method == "POST":
            ttl.clear("v2:")           # a new job or a decision changes the list at once
        return out
    except (EngineError, ValueError) as exc:
        return _error(str(exc), status=400)
    except Exception as exc:
        return _error("Something went wrong on our side. Please try again.", exc)


async def create(request: Request) -> JSONResponse:
    async def go(r):
        body = await _json(r)
        job = _engine().create_job(str(body.get("company") or ""), body.get("website"), body.get("focus"))
        return JSONResponse(_dump(job))
    return await _guarded(go, request)


async def create_batch(request: Request) -> JSONResponse:
    async def go(r):
        from atlas.v2.batch import parse_names
        body = await _json(r)
        names = body.get("companies") if isinstance(body.get("companies"), list) else parse_names(str(body.get("text") or ""))
        res = _engine().create_jobs([str(n).strip() for n in names if str(n).strip()], body.get("website"), body.get("focus"))
        return JSONResponse({"created": [_dump(j) for j in res["created"]], "skipped": res["skipped"]})
    return await _guarded(go, request)


def build_list() -> dict:
    eng = _engine()
    return {"jobs": [_dump(j) for j in eng.list_jobs()], "reminders": [j.job_id for j in eng.overdue()]}


async def list_jobs(request: Request) -> JSONResponse:
    async def go(r):
        # reading every job from the Volume takes seconds; keep the list for 8 s (it also refreshes after any POST)
        return JSONResponse(ttl.cached("v2:list", 30, build_list) if ttl else build_list())
    return await _guarded(go, request)


async def get_job(request: Request) -> JSONResponse:
    async def go(r):
        return JSONResponse(_dump(_engine().get_job(r.path_params["job_id"])))
    return await _guarded(go, request)


async def decision(request: Request) -> JSONResponse:
    async def go(r):
        from pydantic import ValidationError
        from atlas.v2.models import Decision
        body = await _json(r)
        try:
            d = Decision.model_validate({k: body[k] for k in ("checkpoint", "action", "feedback", "edits", "by") if k in body})
        except ValidationError:
            raise ValueError("The decision needs a checkpoint (CP1 to CP4) and an action (approve, edit or reject).")
        return JSONResponse(_dump(_engine().decide(r.path_params["job_id"], d)))
    return await _guarded(go, request)


async def retry(request: Request) -> JSONResponse:
    async def go(r):
        return JSONResponse(_dump(_engine().retry(r.path_params["job_id"])))
    return await _guarded(go, request)


async def report(request: Request):
    async def go(r):
        from atlas.v2 import report as report_mod
        fmt = r.path_params["fmt"]
        if fmt not in MIME:
            raise ValueError("Choose pptx, pdf or docx.")
        job = _engine().get_job(r.path_params["job_id"])
        try:
            data = report_mod.export(job, fmt)
        except NotImplementedError as exc:
            return _error(f"The {fmt} download is not ready yet.", exc, status=501)
        name = "".join(ch if ch.isalnum() else "_" for ch in job.company)[:60] or "startup"
        return Response(data, media_type=MIME[fmt], headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"'})
    return await _guarded(go, request)


async def registry(request: Request) -> JSONResponse:
    async def go(r):
        return JSONResponse(_engine().registry.snapshot())
    return await _guarded(go, request)


routes = [
    Route("/api/v2/jobs", create, methods=["POST"]),
    Route("/api/v2/jobs", list_jobs, methods=["GET"]),
    Route("/api/v2/jobs/batch", create_batch, methods=["POST"]),
    Route("/api/v2/jobs/{job_id}", get_job, methods=["GET"]),
    Route("/api/v2/jobs/{job_id}/decision", decision, methods=["POST"]),
    Route("/api/v2/jobs/{job_id}/retry", retry, methods=["POST"]),
    Route("/api/v2/jobs/{job_id}/report/{fmt}", report, methods=["POST"]),
    Route("/api/v2/registry", registry, methods=["GET"]),
]
