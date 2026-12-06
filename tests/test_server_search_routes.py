"""Integration tests verifying routes_search is registered in web/api/server.py behind Guard middleware.

Offline only: uses mocks, never enables search_enabled on live settings, never contacts Firecrawl or Databricks.
"""
import importlib.util
import sys
from pathlib import Path

from starlette.testclient import TestClient

from atlas.models import ScoutSettings

ROOT = Path(__file__).resolve().parent.parent


def _load_server():
    spec = importlib.util.spec_from_file_location("web_api_server_under_test", ROOT / "web" / "api" / "server.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["web_api_server_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeClient:
    def estimate(self, n, limit=10):
        return 2 * n

    def credits_used_this_month(self):
        return 0

    def credits_left_this_month(self):
        return 900


class _FakeStore:
    def read_json_or_none(self, path):
        return None


def test_server_registers_all_search_routes_and_enforces_guards(monkeypatch):
    srv = _load_server()
    rs = sys.modules["web.api.routes_search"]
    monkeypatch.setattr(rs, "_settings", lambda: ScoutSettings(search_enabled=False))
    monkeypatch.setattr(rs, "_client", lambda s: _FakeClient())
    monkeypatch.setattr(rs, "_key_is_set", lambda: False)
    monkeypatch.setattr(rs, "_store", lambda: _FakeStore())
    monkeypatch.setitem(rs._job, "state", "idle")

    registered = {getattr(r, "path", None) for r in srv.app.routes}
    assert {
        "/api/search/credits",
        "/api/sources/find",
        "/api/sources/shortlist",
        "/api/sources/add",
        "/api/blocked",
        "/api/blocked/{run_id}",
        "/api/blocked/review",
    }.issubset(registered)

    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")

    res = client.get("/api/search/credits")
    assert res.status_code == 200
    body = res.json()
    assert body["search_enabled"] is False
    assert body["can_find"] is False
    assert body["find_cost"] == 10

    shortlist = client.get("/api/sources/shortlist")
    assert shortlist.status_code == 200
    assert shortlist.json()["state"] == "idle"

    # Guard rejects non-JSON POST (415) and cross-site Origin (403)
    bad_ct = client.post("/api/sources/find", content="confirm=true", headers={"content-type": "text/plain"})
    assert bad_ct.status_code == 415

    bad_origin = client.post(
        "/api/sources/find",
        json={"confirm": True},
        headers={"origin": "https://evil.example"},
    )
    assert bad_origin.status_code == 403

    # With search_enabled=False, POST /api/sources/find refuses with 409 and consumes no credits
    refused = client.post("/api/sources/find", json={"confirm": True})
    assert refused.status_code == 409
    assert "switched off" in refused.json()["error"]

    # Add endpoint validates inputs (400), handles missing candidate (404), and delegates cleanly to find_sources.add_to_sources
    assert client.post("/api/sources/add", json={"candidate_id": "abc"}).status_code == 400
    from atlas.scout import find_sources as fs
    monkeypatch.setattr(fs, "add_to_sources", lambda cid, by: (_ for _ in ()).throw(KeyError(cid)))
    assert client.post("/api/sources/add", json={"candidate_id": "missing", "by": "Parth"}).status_code == 404
    calls = []
    monkeypatch.setattr(fs, "add_to_sources", lambda cid, by: calls.append((cid, by)))
    added = client.post("/api/sources/add", json={"candidate_id": "cand_1", "by": "Parth"})
    assert added.status_code == 200 and added.json()["added"] is True and calls == [("cand_1", "Parth")]
