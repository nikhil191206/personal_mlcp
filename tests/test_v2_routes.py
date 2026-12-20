"""The Version 2 routes, registered in web/api/server.py behind the same guard as the other routes. Offline only."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from starlette.testclient import TestClient

from atlas.v2 import assess, extract, planner, report, review
from atlas.v2.engine import Engine
from atlas.v2.models import Document
from atlas.v2.profile import Profile
from atlas.v2.registry import Registry
from atlas.v2.store import JobStore, MemoryBackend

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def client(monkeypatch):
    spec = importlib.util.spec_from_file_location("web_api_server_v2_test", ROOT / "web" / "api" / "server.py")
    srv = importlib.util.module_from_spec(spec); sys.modules["web_api_server_v2_test"] = srv; spec.loader.exec_module(srv)
    backend = MemoryBackend()
    research = NS(collect=lambda job, feedback=None: [Document(doc_id="d1", url="https://sec.gov/f", title="8-K", channel="sec_edgar")])
    engine = Engine(JobStore(backend), Profile(), NS(planner=planner, research=research, extract=extract, assess=assess,
                                                     review=review, report=report), Registry(backend, refused=lambda: set()))
    routes_v2 = sys.modules["web.api.routes_v2"]
    monkeypatch.setattr(routes_v2, "_engine", lambda: engine)
    return TestClient(srv.app, base_url="http://127.0.0.1:8765")


def test_routes_are_registered(client):
    paths = {getattr(r, "path", None) for r in client.app.routes}
    assert {"/api/v2/jobs", "/api/v2/jobs/batch", "/api/v2/jobs/{job_id}", "/api/v2/jobs/{job_id}/decision",
            "/api/v2/jobs/{job_id}/retry", "/api/v2/jobs/{job_id}/report/{fmt}", "/api/v2/registry"} <= paths


def test_full_flow_over_http(client):
    r = client.post("/api/v2/jobs", json={"company": "ABC Compressors", "website": "abc.com", "focus": "heat"})
    assert r.status_code == 200
    job = r.json(); jid = job["job_id"]
    assert job["status"] == "AWAITING_CP1" and job["website"] == "https://abc.com"
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        r = client.post(f"/api/v2/jobs/{jid}/decision", json={"checkpoint": cp, "action": "approve", "by": "tester"})
        assert r.status_code == 200, r.text
    assert r.json()["status"] == "DONE"
    listing = client.get("/api/v2/jobs").json()
    assert [j["job_id"] for j in listing["jobs"]] == [jid] and listing["reminders"] == []
    assert client.get(f"/api/v2/jobs/{jid}").json()["report"]["values"]["ceo"] == "to complete"
    assert client.get("/api/v2/registry").json()["trusted"] == []


def test_readable_errors(client):
    assert client.post("/api/v2/jobs", json={"company": " "}).json()["error"] == "Please enter the startup's name."
    assert client.post("/api/v2/jobs", content="not json", headers={"content-type": "application/json"}).status_code == 400
    assert client.post("/api/v2/jobs", content="x", headers={"content-type": "text/plain"}).status_code == 415
    assert client.get("/api/v2/jobs/job_20260101T000000Z_abcd").status_code == 400
    jid = client.post("/api/v2/jobs", json={"company": "A"}).json()["job_id"]
    r = client.post(f"/api/v2/jobs/{jid}/decision", json={"checkpoint": "CP3", "action": "approve"})
    assert r.status_code == 400 and "waiting at CP1" in r.json()["error"]
    r = client.post(f"/api/v2/jobs/{jid}/decision", json={"checkpoint": "CP9", "action": "approve"})
    assert r.status_code == 400 and "checkpoint" in r.json()["error"]
    assert client.post(f"/api/v2/jobs/{jid}/report/pdf", json={}).status_code in (200, 400, 409)
    assert client.post(f"/api/v2/jobs/{jid}/report/exe", json={}).status_code == 400


def test_batch_from_pasted_text_skips_duplicates(client):
    r = client.post("/api/v2/jobs/batch", json={"text": "Alpha\nBeta\nalpha"}).json()
    assert [j["company"] for j in r["created"]] == ["Alpha", "Beta"] and r["skipped"][0]["name"] == "alpha"
    again = client.post("/api/v2/jobs/batch", json={"companies": ["Beta", "Delta"]}).json()
    assert [j["company"] for j in again["created"]] == ["Delta"]


def test_other_sites_cannot_post(client):
    r = client.post("/api/v2/jobs", json={"company": "A"}, headers={"origin": "http://evil.example"})
    assert r.status_code == 403
