"""Local API for the Market Scout website (React). Started by `npm run dev`; listens on 127.0.0.1 only.

The browser never sees the Databricks token: this process reads and writes the Volume through the team's own
code in personal_mlcp (atlas.storage, atlas.review, settings_store, classify_sources, write_brief) and starts
reruns as `python -m atlas.run` exactly like the team's Streamlit app. Nothing is written to the laptop.
Set ATLAS_REPO if the repo is not at ../personal_mlcp.
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import sys
import threading
import time
import typing
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
_default_repo = WEB.parent if (WEB.parent / "atlas").is_dir() else WEB.parent / "personal_mlcp"
REPO = Path(os.environ.get("ATLAS_REPO", _default_repo)).resolve()
if not (REPO / "atlas").is_dir():
    sys.exit(f"Repo not found at {REPO}. Set ATLAS_REPO to the personal_mlcp folder.")
sys.path.insert(0, str(REPO))
os.chdir(REPO)  # config/ paths and the rerun subprocess expect the repo folder

from pydantic import ValidationError  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.middleware import Middleware  # noqa: E402
from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.middleware.trustedhost import TrustedHostMiddleware  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import FileResponse, JSONResponse, Response  # noqa: E402
from starlette.routing import Route  # noqa: E402

from app.lib.settings_ui import load_technology_labels  # noqa: E402
from app.lib.simple import classify_sources, start_rerun  # noqa: E402
from atlas import review, storage  # noqa: E402
from atlas.compliance import load_register  # noqa: E402
from atlas.models import EventType, OutputEnvelope, ScoutSettings  # noqa: E402
from atlas.report.brief import brief_path, write_brief  # noqa: E402
from atlas.scout import settings_store  # noqa: E402
from atlas.models import CompanyIndex  # noqa: E402
from web.api import ttl  # noqa: E402
from web.api.routes_blocked import routes as blocked_routes  # noqa: E402
from web.api.routes_search import routes as search_routes  # noqa: E402
from web.api.routes_v2 import routes as v2_routes  # noqa: E402

RUN_FILE = re.compile(r"^poc_([0-9]{8}T[0-9]{6}Z)\.json$")
MIME = {"pdf": "application/pdf",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
BRAIN_WEIGHTS = REPO / "atlas" / "brain" / "weights" / "fact_scorer_v1.joblib"
BRAIN_CARD = REPO / "atlas" / "brain" / "weights" / "fact_scorer_v1.json"
DATASET_PATH = REPO / "labelling" / "dataset.json"
PREDICTIONS_PATH = REPO / "labelling" / "predictions" / "fact_scorer_v1.json"
EVAL_DOC_PATH = REPO / "docs" / "brain_results.md"


def _read_json_safe(path: Path) -> tuple[bool, dict]:
    if not path.is_file():
        return False, {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict), data if isinstance(data, dict) else {}
    except Exception:
        return False, {}


def _predictions_match(
    preds: dict,
    card: dict,
    ds: dict,
) -> tuple[bool, Optional[str]]:
    """Best-effort check linking PredictionsFile to weights card and dataset (within current PredictionsFile schema)."""
    pred_items = preds.get("items")
    if not isinstance(pred_items, list) or not pred_items:
        return False, "Predictions file is empty or malformed."
    if preds.get("model") != card.get("model"):
        return False, f"Predictions model {preds.get('model')!r} does not match weights model {card.get('model')!r}."
    card_thresh = card.get("threshold")
    pred_thresh = preds.get("threshold")
    try:
        if card_thresh is None or pred_thresh is None or abs(float(pred_thresh) - float(card_thresh)) > 1e-4:
            return False, f"Predictions threshold {pred_thresh!r} does not match model card threshold {card_thresh!r}."
    except (TypeError, ValueError):
        return False, "Invalid threshold value in predictions or model card."
    pred_ids = {p.get("id") for p in pred_items if isinstance(p, dict) and p.get("id")}
    test_ids = {
        it.get("id")
        for it in (ds.get("items") or [])
        if isinstance(it, dict) and it.get("split") == "test" and it.get("id")
    }
    missing = test_ids - pred_ids
    if not test_ids or missing:
        return False, f"Predictions file does not cover held-out dataset test items ({len(missing)} missing)."
    return True, None


def _evaluation_from_doc(expected_dataset_id: Optional[str]) -> tuple[str, bool, Optional[str]]:
    """Inspect docs/brain_results.md strictly for the expected dataset; returns (evaluation_status, approved_as_default, note)."""
    if not expected_dataset_id or not EVAL_DOC_PATH.is_file():
        return "pending", False, None
    try:
        text = EVAL_DOC_PATH.read_text(encoding="utf-8")
    except Exception:
        return "pending", False, None
    if f"**Dataset ID:** `{expected_dataset_id}`" not in text:
        return "pending", False, "Evaluation report does not match the active dataset ID."
    if "**Model status:** **PENDING**" in text:
        return "pending", False, None
    pass_phrase = "the model beats the rules on precision with recall within 0.05, so it becomes the default"
    fail_phrase = "the model does not, so the rules stay the default"
    if pass_phrase in text:
        return "passed", True, None
    if fail_phrase in text:
        return "failed", False, None
    return "pending", False, None


def _brain_provenance() -> dict[str, Any]:
    """Inspect local model card, predictions, dataset, and evaluation report without conflating provenance and evaluation."""
    weights_present = BRAIN_WEIGHTS.is_file()
    card_present, card = _read_json_safe(BRAIN_CARD)
    ds_present, ds = _read_json_safe(DATASET_PATH)
    predictions_present, preds = _read_json_safe(PREDICTIONS_PATH)

    expected_dataset_id = ds.get("dataset_id") if ds_present else None
    trained_dataset_id = card.get("dataset_id") if card_present else None
    synthetic_only = card.get("synthetic_only") if card_present else None
    threshold = card.get("threshold") if card_present else None

    preds_match = False
    preds_mismatch_reason: Optional[str] = None
    if predictions_present and card_present and ds_present:
        preds_match, preds_mismatch_reason = _predictions_match(preds, card, ds)

    provenance_valid = bool(
        weights_present
        and card_present
        and synthetic_only is False
        and expected_dataset_id
        and trained_dataset_id == expected_dataset_id
        and predictions_present
        and preds_match
    )

    evaluation_status, approved_as_default, eval_note = _evaluation_from_doc(expected_dataset_id)
    if not provenance_valid:
        evaluation_status = "pending"
        approved_as_default = False

    if not weights_present or not card_present:
        status_message = "Scoring model weights or model card are unavailable; facts currently rely on the rules baseline."
    elif synthetic_only is True:
        status_message = (
            f"Model scores withheld: local weights ({trained_dataset_id or 'synthetic'}) are synthetic-only; "
            f"awaiting Sachi's real-data retraining on {expected_dataset_id or 'labelling/dataset.json'}."
        )
    elif expected_dataset_id and trained_dataset_id != expected_dataset_id:
        status_message = (
            f"Model dataset mismatch: weights were trained on {trained_dataset_id or 'unknown'}, "
            f"expected {expected_dataset_id}."
        )
    elif not predictions_present:
        status_message = "Real-data predictions and evaluation are pending (labelling/predictions/fact_scorer_v1.json not found)."
    elif not preds_match:
        status_message = f"Predictions artefact stale or mismatched: {preds_mismatch_reason}"
    elif evaluation_status == "pending":
        status_message = (
            f"Real-data provenance verified ({expected_dataset_id}), but held-out test evaluation in docs/brain_results.md is pending; rules stay the default."
        )
    elif evaluation_status == "failed":
        status_message = (
            f"Real-data provenance verified ({expected_dataset_id}), but the model did not beat the rules baseline; rules stay the default."
        )
    else:
        status_message = f"Real-data scoring model verified and passed evaluation against {expected_dataset_id}."

    return {
        "model": card.get("model", "fact_scorer_v1") if card_present else "fact_scorer_v1",
        "weights_present": weights_present,
        "card_present": card_present,
        "trained_dataset_id": trained_dataset_id,
        "expected_dataset_id": expected_dataset_id,
        "synthetic_only": synthetic_only,
        "threshold": threshold,
        "predictions_present": predictions_present,
        "predictions_match_weights": preds_match,
        "provenance_valid": provenance_valid,
        "evaluation_status": evaluation_status,
        "approved_as_default": approved_as_default,
        "predictions_schema_gap": "PredictionsFile omits dataset_id and trained_at; matching verifies model, threshold, and test IDs.",
        "status_message": eval_note or status_message if (evaluation_status == "pending" and eval_note and provenance_valid) else status_message,
    }

_lock = threading.Lock()
_state: dict[str, typing.Any] = {"watcher": None, "pending": False}
_envelopes: dict[str, OutputEnvelope] = {}  # a finished run's output never changes


def error(message: str, exc: Exception | None = None, status: int = 500) -> JSONResponse:
    detail = f"{type(exc).__name__}: {exc}" if exc else ""
    return JSONResponse({"error": message, "detail": detail}, status_code=status)


def prefix() -> str:
    try:
        return storage.get_settings().atlas_path_prefix.strip("/")
    except Exception:
        return ""


def run_ids() -> list[str]:
    try:
        names = storage.list_dir("output")
    except Exception as exc:
        if "NotFound" in type(exc).__name__ or "not exist" in str(exc).lower():
            return []
        raise
    return sorted((m.group(1) for n in names if (m := RUN_FILE.match(n.rstrip("/")))), reverse=True)


def envelope(run_id: str) -> OutputEnvelope:
    if run_id not in _envelopes:
        _envelopes[run_id] = OutputEnvelope.model_validate(storage.read_json(f"output/poc_{run_id}.json"))
    return _envelopes[run_id]


def rerun(reason: str) -> dict:
    """Start a rerun, or queue exactly one more if a run is going (same behaviour as the team's app)."""
    with _lock:
        watcher = _state["watcher"]
        if watcher is not None and watcher.running:
            _state["pending"] = True
            return {"started": False, "queued": True}
        _state["watcher"] = start_rerun(reason)
        return {"started": True, "queued": False}


# ---------- routes ----------

def health(_: Request) -> JSONResponse:
    p = prefix()
    return JSONResponse({"prefix": p, "demo_folders": p == ""})


def runs(_: Request) -> JSONResponse:
    try:
        ids = run_ids()
    except Exception as exc:
        return error("Could not reach the data store. Check DATABRICKS_HOST and DATABRICKS_TOKEN in .env.", exc)
    return JSONResponse({"runs": ids, "latest": ids[0] if ids else None})


def run_detail(request: Request) -> JSONResponse:
    run_id = request.path_params["run_id"]
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id):
        return error("Not a run id.", status=400)
    try:
        env = envelope(run_id)
    except ValidationError as exc:
        return error(f"The run {run_id} does not match the data contract.", exc)
    except Exception as exc:
        return error(f"The run {run_id} could not be read.", exc)
    return JSONResponse(env.model_dump(mode="json"))


def settings_get(_: Request) -> JSONResponse:
    try:
        current = settings_store.load_settings()
    except Exception as exc:
        return error("The saved settings could not be read.", exc)
    return JSONResponse({"settings": current.model_dump(mode="json"),
                         "options": {"regions": ["US", "CA", "MX"],
                                     "technologies": load_technology_labels(),
                                     "event_types": list(typing.get_args(EventType))}})


async def settings_post(request: Request) -> JSONResponse:
    body = await request.json()
    allowed = ("regions", "recent_months", "technologies", "event_types",
               "extra_compressor_keywords", "excluded_keywords")
    try:
        current = settings_store.load_settings()
        new = ScoutSettings.model_validate({**current.model_dump(), **{k: body[k] for k in allowed if k in body}})
        settings_store.save_settings(new)
    except ValidationError as exc:
        return error("Not saved: some values are not valid.", exc, 400)
    except Exception as exc:
        return error("Not saved.", exc)
    return JSONResponse({"saved": True, **rerun("new filters")})


def facts_get(_: Request) -> JSONResponse:
    try:
        return JSONResponse({"decisions": review.load_fact_decisions(), "brain": _brain_provenance()})
    except Exception as exc:
        return error("The saved decisions could not be read.", exc)


async def facts_post(request: Request) -> JSONResponse:
    body = await request.json()
    try:
        decisions = review.load_fact_decisions()
        for item_id, value in (body.get("decisions") or {}).items():
            if value in ("approved", "denied"):
                decisions[item_id] = value
            else:
                decisions.pop(item_id, None)
        review.save_fact_decisions(decisions)
        _company_cache.clear()
    except Exception as exc:
        return error("Not saved.", exc)
    return JSONResponse({"saved": True, **rerun("your fact decisions")})


def _sources_groups():
    confirmations = review.load_source_confirmations()
    rejected = {d.candidate_id for d in settings_store.load_decisions() if d.decision == "rejected"}
    return classify_sources(load_register(), settings_store.load_candidates(), confirmations, rejected)


def sources_get(_: Request) -> JSONResponse:
    try:
        groups = ttl.cached("sources:groups", 60, _sources_groups)   # the Volume answers in about 4 s; a write clears this
    except Exception as exc:
        return error("The sources could not be read.", exc)
    return JSONResponse(groups)


async def sources_post(request: Request) -> JSONResponse:
    body = await request.json()
    source_id, value = body.get("id"), body.get("value")
    if not source_id or value not in ("confirmed", "pending"):
        return error("Send an id and a value of confirmed or pending.", status=400)
    try:
        confirmations = review.load_source_confirmations()
        confirmations[source_id] = value
        review.save_source_confirmations(confirmations)
        ttl.clear("sources")
    except Exception as exc:
        return error("Not saved.", exc)
    return JSONResponse({"saved": True, **rerun("a source decision")})


def rerun_status(_: Request) -> JSONResponse:
    with _lock:
        watcher = _state["watcher"]
        if watcher is None:
            return JSONResponse({"state": "idle"})
        if not watcher.running and _state["pending"]:
            _state["pending"] = False
            _state["watcher"] = watcher = start_rerun("your latest changes")
        if watcher.running:
            n, total = watcher.progress()
            return JSONResponse({"state": "running", "reason": watcher.reason, "n": n, "total": total,
                                 "last_line": watcher.last_line()[:160], "queued": _state["pending"]})
        if watcher.exit_code == 0:
            return JSONResponse({"state": "done", "reason": watcher.reason})
        return JSONResponse({"state": "failed", "exit_code": watcher.exit_code, "tail": watcher.lines[-8:]})


def report(request: Request) -> Response:
    run_id, fmt = request.path_params["run_id"], request.path_params["fmt"]
    if fmt not in MIME or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id):
        return error("Unknown run or format.", status=400)
    try:
        write_brief(run_id, fmt)
        data = storage.read_bytes(brief_path(run_id, fmt))
    except Exception as exc:
        return error("The report could not be built.", exc)
    return Response(data, media_type=MIME[fmt],
                    headers={"Content-Disposition": f'attachment; filename="brief_{run_id}.{fmt}"'})


_company_cache: dict[str, tuple[float, tuple]] = {}
COMPANY_CACHE_S = 60  # building the index reads several files from Databricks (about 2 s), so keep it for a minute


def company_index(run_id: str) -> tuple[CompanyIndex, list]:
    hit = _company_cache.get(run_id)
    if hit and time.time() - hit[0] < COMPANY_CACHE_S:
        return hit[1]
    result = _company_index(run_id)
    _company_cache[run_id] = (time.time(), result)
    return result


def _company_index(run_id: str) -> tuple[CompanyIndex, list]:
    """The stored company index of a run (it has the website profiles if `atlas.companies --fetch-profiles`
    was run), else one built now from the run's output. Items always come back validated."""
    from atlas.companies import build_index
    try:
        decisions = review.load_fact_decisions()
    except Exception:
        decisions = {}
    built, items = build_index(envelope(run_id), decisions)
    path = f"companies/{run_id}/index.json"
    try:
        if storage.exists(path):
            stored = CompanyIndex.model_validate(storage.read_json(path))
            by_id = {p.company_id: p for p in stored.companies}
            # keep the website parts (contacts, logo, images) from the stored copy, the counts from now
            built.companies = [p.model_copy(update={k: getattr(by_id[p.company_id], k) for k in
                                                    ("website", "contacts", "logo", "images", "profile_status", "profile_fetched_at")})
                               if p.company_id in by_id else p for p in built.companies]
    except Exception:
        pass
    return built, items


def companies(request: Request) -> JSONResponse:
    run_id = request.path_params["run_id"]
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id):
        return error("Not a run id.", status=400)
    try:
        index, items = company_index(run_id)
    except Exception as exc:
        return error(f"The companies of run {run_id} could not be built.", exc)
    return JSONResponse({"index": index.model_dump(mode="json"),
                         "items": {i.id: i.model_dump(mode="json") for i in items}})


def company_report(request: Request) -> Response:
    run_id, cid, fmt = request.path_params["run_id"], request.path_params["company_id"], request.path_params["fmt"]
    if fmt not in MIME or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id) or not re.fullmatch(r"[a-z0-9-]{1,80}", cid):
        return error("Unknown run, company or format.", status=400)
    try:
        from atlas.report.company_report import company_report_path, write_company_report
        index, items = company_index(run_id)
        write_company_report(run_id, cid, fmt, index=index, items=items)
        data = storage.read_bytes(company_report_path(run_id, cid, fmt))
    except KeyError as exc:
        return error("No such company in this run.", exc, 404)
    except Exception as exc:
        return error("The company report could not be built.", exc)
    return Response(data, media_type=MIME[fmt],
                    headers={"Content-Disposition": f'attachment; filename="{cid}_{run_id}.{fmt}"'})


# ---------- one-process mode: this server also serves the built website (`npm start`) ----------

SERVE = os.environ.get("SCOUT_SERVE") == "1"
DIST = WEB / "dist"
HOST = os.environ.get("SCOUT_HOST", "127.0.0.1")
PUBLIC = HOST not in ("127.0.0.1", "localhost")  # listening beyond this laptop (a cloud host)
if SERVE and PUBLIC and not os.environ.get("SCOUT_PASSWORD"):
    sys.exit("Refusing to start on a public address without SCOUT_PASSWORD. Set a strong password first.")
PASSWORD = (os.environ.get("SCOUT_PASSWORD") or secrets.token_urlsafe(9)) if SERVE else None
ALLOWED_HOSTS = ["127.0.0.1", "localhost"] + [h.strip() for h in os.environ.get("SCOUT_ALLOWED_HOSTS", "").split(",") if h.strip()]
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):  # Render sets this to the service's public name
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

# Failed logins per client address in the last 10 minutes; 10 failures blocks that address for the rest of the window.
_failures: dict[str, list[float]] = {}
WINDOW_S, MAX_FAILURES = 600, 10


def client_ip(request: Request) -> str:
    # Behind the host's proxy the LAST address in X-Forwarded-For is the one the proxy itself saw; earlier ones can be
    # forged by the client, so they are not used.
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[-1].strip() if forwarded else (request.client.host if request.client else "?")) or "?"


async def healthz(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


async def site(request: Request) -> Response:
    """Static files from dist/, and index.html for any page route (the site does its own routing)."""
    rel = request.path_params.get("path", "")
    target = (DIST / rel).resolve()
    if rel and DIST.resolve() in target.parents and target.is_file():
        return FileResponse(target)
    return FileResponse(DIST / "index.html")


class Guard(BaseHTTPMiddleware):
    """Blocks requests from other web pages, and asks for the password in one-process mode.

    - A POST must be JSON. A page on another site cannot send JSON to us without our permission, so this stops a
      malicious page from making our logged-in browser save settings or start a run.
    - If the browser sends an Origin header, it must be this server's own address.
    - With SCOUT_SERVE=1 every request needs the password (HTTP Basic; any user name).
    """

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/healthz":  # for the host's health check; reveals nothing
            return await call_next(request)
        if request.method == "POST":
            if not request.headers.get("content-type", "").startswith("application/json"):
                return JSONResponse({"error": "Requests must be JSON.", "detail": ""}, status_code=415)
        origin = request.headers.get("origin")
        if origin and origin.split("://", 1)[-1] != request.headers.get("host", ""):
            return JSONResponse({"error": "Request from another site refused.", "detail": ""}, status_code=403)
        if PASSWORD is not None:
            ip, now = client_ip(request), time.time()
            recent = [t for t in _failures.get(ip, []) if now - t < WINDOW_S]
            _failures[ip] = recent
            if len(recent) >= MAX_FAILURES:
                return Response("Too many wrong passwords. Try again in a few minutes.", status_code=429)
            sent = ""
            header = request.headers.get("authorization", "")
            if header.lower().startswith("basic "):
                try:
                    sent = base64.b64decode(header[6:]).decode("utf-8", "replace").partition(":")[2]
                except Exception:
                    sent = ""
            if not secrets.compare_digest(sent.encode(), PASSWORD.encode()):
                if header:  # a wrong password counts; the first prompt with no credentials does not
                    _failures[ip].append(now)
                return Response("Password required.", status_code=401,
                                headers={"WWW-Authenticate": 'Basic realm="Market Scout"'})
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


routes = [
    Route("/healthz", healthz),
    Route("/api/health", health),
    Route("/api/runs", runs),
    Route("/api/runs/{run_id}", run_detail),
    Route("/api/settings", settings_get, methods=["GET"]),
    Route("/api/settings", settings_post, methods=["POST"]),
    Route("/api/facts", facts_get, methods=["GET"]),
    Route("/api/facts", facts_post, methods=["POST"]),
    Route("/api/sources", sources_get, methods=["GET"]),
    Route("/api/sources", sources_post, methods=["POST"]),
    Route("/api/rerun", rerun_status),
    Route("/api/reports/{run_id}/{fmt}", report, methods=["POST"]),
    Route("/api/companies/{run_id}", companies),
    Route("/api/companies/{run_id}/{company_id}/report/{fmt}", company_report, methods=["POST"]),
    *blocked_routes,
    *search_routes,
    *v2_routes,
]
if SERVE:
    if not (DIST / "index.html").is_file():
        sys.exit("The website is not built. Run `npm run build` in web/ first (or use `npm start`).")
    routes += [Route("/", site), Route("/{path:path}", site)]

middleware = [Middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS), Middleware(Guard)]
app = Starlette(routes=routes, middleware=middleware)

def _keep_pages_warm() -> None:
    """The Volume answers in 2 to 15 s, so the pages that read it are prepared in the background, each on its own
    thread, and refreshed all the time. A person opening Startups, Sources or Find sources gets the answer at once."""
    from web.api import routes_search, routes_v2

    def loop(key, fn, every):
        while True:
            try:
                ttl.put(key, fn())
            except Exception:
                pass          # a failed refresh keeps the older answer; the page itself shows real errors
            time.sleep(every)

    for key, fn, every in (("v2:list", routes_v2.build_list, 8), ("sources:groups", _sources_groups, 25),
                           ("search:credits", routes_search._credits, 25), ("search:shortlist", routes_search.read_saved_shortlist, 15)):
        threading.Thread(target=loop, args=(key, fn, every), daemon=True).start()


if __name__ == "__main__":
    import uvicorn
    _keep_pages_warm()
    for stream in (sys.stdout, sys.stderr):  # a folder name with non-Latin letters must not crash the start-up message
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    port =int(os.environ.get("PORT") or os.environ.get("SCOUT_API_PORT", "8765"))
    print(f"Market Scout API on http://{HOST}:{port} (repo: {REPO}, prefix: {prefix() or 'DEMO FOLDERS'})", flush=True)
    if SERVE and not PUBLIC:
        print(f"\n  OPEN  http://127.0.0.1:{port}\n  LOGIN user: scout   password: {PASSWORD}\n"
              "  (local only; set SCOUT_PASSWORD to choose your own)\n", flush=True)
    elif SERVE:
        print("Serving the website with a password (the password is not printed). "
              f"Allowed host names: {', '.join(ALLOWED_HOSTS)}", flush=True)
    uvicorn.run(app, host=HOST, port=port, log_level="warning", proxy_headers=True, forwarded_allow_ips="*")
