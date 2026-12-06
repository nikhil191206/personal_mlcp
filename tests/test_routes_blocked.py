"""Stage 4, Task P5: tests for web/api/routes_blocked.py and server.py Guard wiring (offline)."""
import importlib.util
import json
import sys
from pathlib import Path
import pytest

from starlette.applications import Starlette
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


def _load_routes_blocked():
    spec = importlib.util.spec_from_file_location("routes_blocked_under_test", ROOT / "web" / "api" / "routes_blocked.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["routes_blocked_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_server():
    spec = importlib.util.spec_from_file_location("web_api_server_blocked_test", ROOT / "web" / "api" / "server.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["web_api_server_blocked_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class FakeStore:
    def __init__(self, files=None):
        self.files = {k: json.loads(json.dumps(v)) for k, v in (files or {}).items()}

    def exists(self, path: str) -> bool:
        return path in self.files

    def read_json(self, path: str):
        if path not in self.files:
            raise FileNotFoundError(f"{path} does not exist")
        return json.loads(json.dumps(self.files[path]))

    def list_dir(self, path: str = "") -> list[str]:
        prefix = path.strip("/") + "/" if path.strip("/") else ""
        if not any(k.startswith(prefix) for k in self.files):
            raise FileNotFoundError(f"{path} does not exist")
        seen = set()
        for k in self.files:
            if k.startswith(prefix):
                rest = k[len(prefix):]
                head, sep, _ = rest.partition("/")
                seen.add(head + ("/" if sep else ""))
        return sorted(seen)


def _sample_report(company="Ingersoll Rand", company_id="ingersoll-rand", story_id="story_abc123", item_id="item_1"):
    return {
        "company": company,
        "company_id": company_id,
        "blocked_source_id": f"{company_id.replace('-', '_')}_news",
        "blocked_group": "B",
        "original_url": f"https://www.{company_id}.example/",
        "searched_at": "2026-12-06T09:00:00Z",
        "queries": [f'"{company}" news'],
        "credits_used": 16,
        "notes": ["SEC filings: ok (1 found)"],
        "stories": [
            {
                "story_id": story_id,
                "headline": f"{company} opens new compressor service hub in Ohio",
                "headline_url": "https://trade.example/ir-ohio",
                "grade": "read",
                "gathered_from": [
                    {
                        "name": "Compressor Trade",
                        "url": "https://trade.example/ir-ohio",
                        "domain": "trade.example",
                        "read": True,
                        "item_id": item_id,
                        "why_not_read": None,
                    },
                    {
                        "name": "Other Site",
                        "url": "https://other.example/ir-ohio",
                        "domain": "other.example",
                        "read": False,
                        "item_id": None,
                        "why_not_read": "no_terms_page",
                    },
                ],
                "also_reported_by": ["other.example"],
                "independent_sites": 2,
                "item_ids": [item_id],
                "review": {"status": "waiting", "by": None, "at": None},
            }
        ],
    }


def _sample_envelope(run_id="20261206T090000Z", item_id="item_1"):
    return {
        "run_id": run_id,
        "generated_at": "2026-12-06T09:00:00Z",
        "sources": [],
        "items": [
            {
                "id": item_id,
                "source_id": "found_trade.example",
                "source_name": "Compressor Trade",
                "source_type": "trade_news",
                "source_url": "https://trade.example/ir-ohio",
                "licence_note": "ok",
                "collected_at": "2026-12-06T09:00:00Z",
                "published_at": "2026-12-05",
                "title": "Ingersoll Rand opens new compressor service hub in Ohio",
                "key_facts": ["Ingersoll Rand opened a 40,000 sq ft hub in Columbus, Ohio in December 2026."],
                "page_fingerprint": "fp_1",
                "via_fallback": True,
                "evidence_grade": "read",
                "story_id": "story_abc123",
            }
        ],
    }


def test_blocked_empty_state(monkeypatch):
    rb = _load_routes_blocked()
    store = FakeStore()
    monkeypatch.setattr(rb, "_store", lambda: store)
    monkeypatch.setattr(rb, "_load_reviews", lambda: {})
    client = TestClient(Starlette(routes=rb.routes))

    res = client.get("/api/blocked")
    assert res.status_code == 200
    body = res.json()
    assert body == {"run_id": None, "companies": [], "reviews": {}, "facts_by_item": {}}


def test_blocked_latest_and_run_specific_merge_reviews_and_facts(monkeypatch):
    rb = _load_routes_blocked()
    run_id = "20261206T090000Z"
    reviews = {"story_abc123": {"status": "correct", "by": "Parth", "at": "2026-12-06T09:05:00Z"}}
    store = FakeStore({
        f"blocked/{run_id}/ingersoll-rand.json": _sample_report(),
        f"output/poc_{run_id}.json": _sample_envelope(run_id=run_id),
    })
    monkeypatch.setattr(rb, "_store", lambda: store)
    monkeypatch.setattr(rb, "_load_reviews", lambda: dict(reviews))
    client = TestClient(Starlette(routes=rb.routes))

    latest = client.get("/api/blocked")
    assert latest.status_code == 200
    data = latest.json()
    assert data["run_id"] == run_id
    assert len(data["companies"]) == 1
    story = data["companies"][0]["stories"][0]
    assert story["review"] == reviews["story_abc123"]
    assert "40,000 sq ft hub" in data["facts_by_item"]["item_1"]["key_facts"][0]

    specific = client.get(f"/api/blocked/{run_id}")
    assert specific.status_code == 200 and specific.json()["run_id"] == run_id

    # Invalid run_id (400) and nonexistent run_id (404)
    assert client.get("/api/blocked/not-a-run-id").status_code == 400
    assert client.get("/api/blocked/19990101T000000Z").status_code == 404


def test_blocked_review_post_validates_and_persists_live(monkeypatch):
    rb = _load_routes_blocked()
    run_id = "20261206T090000Z"
    store = FakeStore({f"blocked/{run_id}/ingersoll-rand.json": _sample_report()})
    reviews: dict[str, dict] = {}

    def fake_save(story_id: str, status: str, by: str) -> None:
        reviews[story_id] = {"status": status, "by": by, "at": "2026-12-06T10:00:00Z"}

    monkeypatch.setattr(rb, "_store", lambda: store)
    monkeypatch.setattr(rb, "_load_reviews", lambda: dict(reviews))
    monkeypatch.setattr(rb, "_save_review", fake_save)
    client = TestClient(Starlette(routes=rb.routes))

    for status in ("correct", "wrong", "unsure"):
        r = client.post("/api/blocked/review", json={"story_id": "story_abc123", "status": status, "by": "Parth"})
        assert r.status_code == 200
        assert r.json()["saved"] is True
        assert r.json()["review"]["status"] == status
        got = client.get("/api/blocked").json()
        assert got["companies"][0]["stories"][0]["review"]["status"] == status

    # Invalid inputs refused cleanly with 400
    for bad_payload in (
        {"story_id": "story_abc123", "status": "bogus", "by": "Parth"},
        {"story_id": "story_abc123", "status": "correct", "by": "   "},
        {"story_id": "../bad", "status": "correct", "by": "Parth"},
        {"story_id": "", "status": "wrong", "by": "Parth"},
    ):
        resp = client.post("/api/blocked/review", json=bad_payload)
        assert resp.status_code == 400 and "error" in resp.json()


def test_blocked_routes_registered_behind_server_guard_and_handle_errors(monkeypatch):
    srv = _load_server()
    rb = sys.modules["web.api.routes_blocked"]

    registered = {getattr(r, "path", None) for r in srv.app.routes}
    assert {"/api/blocked", "/api/blocked/{run_id}", "/api/blocked/review"}.issubset(registered)

    monkeypatch.setattr(rb, "_store", lambda: FakeStore({"output/poc_20261206T090000Z.json": _sample_envelope()}))
    monkeypatch.setattr(rb, "_load_reviews", lambda: {})
    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")

    # Output exists with 0 blocked company files -> clean 200 empty list
    ok = client.get("/api/blocked/20261206T090000Z")
    assert ok.status_code == 200 and ok.json()["companies"] == []

    # Guard refuses non-JSON POST (415) and foreign Origin (403)
    assert client.post("/api/blocked/review", content="x=1", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post(
        "/api/blocked/review",
        json={"story_id": "story_abc123", "status": "correct", "by": "Parth"},
        headers={"origin": "https://attacker.example"},
    ).status_code == 403

    # Storage failure returns plain 500 JSON error without crashing server
    def boom():
        raise RuntimeError("databricks offline")

    monkeypatch.setattr(rb, "_store", boom)
    err = client.get("/api/blocked")
    assert err.status_code == 500 and "blocked-website" in err.json()["error"]


def test_spa_dist_serves_blocked_and_find_sources_routes(monkeypatch):
    dist_index = ROOT / "web" / "dist" / "index.html"
    if not dist_index.is_file():
        pytest.skip("web/dist is built with `npm run build` inside web/; skipped on a fresh clone")
    monkeypatch.setenv("SCOUT_SERVE", "1")
    monkeypatch.setenv("SCOUT_PASSWORD", "test-pass")
    spec = importlib.util.spec_from_file_location("web_api_server_spa_test", ROOT / "web" / "api" / "server.py")
    srv = importlib.util.module_from_spec(spec)
    sys.modules["web_api_server_spa_test"] = srv
    spec.loader.exec_module(srv)
    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    auth = ("scout", "test-pass")
    for path in ("/blocked", "/find-sources"):
        resp = client.get(path, auth=auth)
        assert resp.status_code == 200 and "<div id=\"root\">" in resp.text
