"""Stage 4, Task P6b: tests for GET/POST /api/facts model provenance validation and OutputEnvelope fact_candidates contract."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


def _load_server(name: str = "web_api_server_facts_test"):
    spec = importlib.util.spec_from_file_location(name, ROOT / "web" / "api" / "server.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_real_repo_retrained_weights_valid_and_beat_rules(monkeypatch):
    """The repo holds fact_scorer_v1 retrained on the dataset with the focused test labels: provenance checks out and the
    evaluator's D10 verdict is that it beats the rules (precision 0.15 vs 0.06, recall 0.62 vs 0.31 on 306 test sentences)."""
    srv = _load_server("srv_facts_real_state")
    monkeypatch.setattr(srv.review, "load_fact_decisions", lambda: {"item_1": "approved"})
    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")

    res = client.get("/api/facts")
    assert res.status_code == 200
    body = res.json()
    assert body["decisions"] == {"item_1": "approved"}
    brain = body["brain"]
    assert brain["weights_present"] is True
    assert brain["card_present"] is True
    assert brain["trained_dataset_id"] == "ds_06c76e3c_e9ee0f4a+focus_1994a044_8b5a6b46"
    assert brain["expected_dataset_id"] == "ds_06c76e3c_e9ee0f4a+focus_1994a044_8b5a6b46"
    assert brain["synthetic_only"] is False
    assert brain["predictions_present"] is True
    assert brain["provenance_valid"] is True
    assert brain["evaluation_status"] == "passed"
    assert brain["approved_as_default"] is True
    assert "passed evaluation" in brain["status_message"]


def test_provenance_validation_missing_malformed_mismatch_and_valid(tmp_path, monkeypatch):
    srv = _load_server("srv_facts_states")
    monkeypatch.setattr(srv.review, "load_fact_decisions", lambda: {})
    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")

    w = tmp_path / "fact_scorer_v1.joblib"
    c = tmp_path / "fact_scorer_v1.json"
    d = tmp_path / "dataset.json"
    p = tmp_path / "preds.json"
    e = tmp_path / "brain_results.md"
    monkeypatch.setattr(srv, "BRAIN_WEIGHTS", w)
    monkeypatch.setattr(srv, "BRAIN_CARD", c)
    monkeypatch.setattr(srv, "DATASET_PATH", d)
    monkeypatch.setattr(srv, "PREDICTIONS_PATH", p)
    monkeypatch.setattr(srv, "EVAL_DOC_PATH", e)

    # 1. Missing weights
    r = client.get("/api/facts").json()["brain"]
    assert r["weights_present"] is False and r["provenance_valid"] is False
    assert r["evaluation_status"] == "pending" and r["approved_as_default"] is False
    assert "unavailable" in r["status_message"]

    # 2. Malformed card JSON handled safely (no 500)
    w.write_bytes(b"weights")
    c.write_text("{corrupt", encoding="utf-8")
    r2 = client.get("/api/facts").json()["brain"]
    assert r2["card_present"] is False and r2["provenance_valid"] is False

    # 3. Dataset mismatch refused even if synthetic_only=False and predictions file exists
    d.write_text(json.dumps({
        "dataset_id": "ds_real_v2",
        "items": [{"id": "t1", "split": "test", "origin": "real"}],
    }), encoding="utf-8")
    p.write_text(json.dumps({
        "model": "fact_scorer_v1",
        "threshold": 0.72,
        "items": [{"id": "t1", "score": 0.85, "keep": True, "reasons": []}],
    }), encoding="utf-8")
    c.write_text(json.dumps({"model": "fact_scorer_v1", "dataset_id": "ds_old_v1", "synthetic_only": False, "threshold": 0.72}), encoding="utf-8")
    r3 = client.get("/api/facts").json()["brain"]
    assert r3["provenance_valid"] is False and "mismatch" in r3["status_message"]

    # 4. Stale predictions (threshold mismatch or missing test IDs) refused cleanly
    c.write_text(json.dumps({"model": "fact_scorer_v1", "dataset_id": "ds_real_v2", "synthetic_only": False, "threshold": 0.72}), encoding="utf-8")
    p.write_text(json.dumps({
        "model": "fact_scorer_v1",
        "threshold": 0.40,
        "items": [{"id": "t1", "score": 0.85, "keep": True, "reasons": []}],
    }), encoding="utf-8")
    r_stale_th = client.get("/api/facts").json()["brain"]
    assert r_stale_th["provenance_valid"] is False and r_stale_th["predictions_match_weights"] is False
    assert "threshold" in r_stale_th["status_message"]

    p.write_text(json.dumps({
        "model": "fact_scorer_v1",
        "threshold": 0.72,
        "items": [{"id": "other_id", "score": 0.85, "keep": True, "reasons": []}],
    }), encoding="utf-8")
    r_stale_ids = client.get("/api/facts").json()["brain"]
    assert r_stale_ids["provenance_valid"] is False and "missing" in r_stale_ids["status_message"]

    # 5. Matching provenance + PENDING evaluation report => provenance_valid=True BUT evaluation_status='pending', approved_as_default=False
    p.write_text(json.dumps({
        "model": "fact_scorer_v1",
        "threshold": 0.72,
        "items": [{"id": "t1", "score": 0.85, "keep": True, "reasons": []}],
    }), encoding="utf-8")
    e.write_text("- **Dataset ID:** `ds_real_v2`\n- **Model status:** **PENDING**\n", encoding="utf-8")
    r_pending = client.get("/api/facts").json()["brain"]
    assert r_pending["provenance_valid"] is True
    assert r_pending["evaluation_status"] == "pending"
    assert r_pending["approved_as_default"] is False
    assert r_pending["threshold"] == 0.72

    # 6. Evaluation report from wrong dataset stays 'pending'
    e.write_text("- **Dataset ID:** `ds_stale`\n**Result:** the model beats the rules on precision with recall within 0.05, so it becomes the default.\n", encoding="utf-8")
    r_wrong_doc = client.get("/api/facts").json()["brain"]
    assert r_wrong_doc["provenance_valid"] is True
    assert r_wrong_doc["evaluation_status"] == "pending" and r_wrong_doc["approved_as_default"] is False

    # 7. Matching evaluation report FAIL => evaluation_status='failed', approved_as_default=False
    e.write_text("- **Dataset ID:** `ds_real_v2`\n**Result:** the model does not, so the rules stay the default.\n", encoding="utf-8")
    r_fail = client.get("/api/facts").json()["brain"]
    assert r_fail["provenance_valid"] is True
    assert r_fail["evaluation_status"] == "failed" and r_fail["approved_as_default"] is False

    # 8. Matching evaluation report PASS => evaluation_status='passed', approved_as_default=True
    e.write_text("- **Dataset ID:** `ds_real_v2`\n**Result:** the model beats the rules on precision with recall within 0.05, so it becomes the default.\n", encoding="utf-8")
    r_pass = client.get("/api/facts").json()["brain"]
    assert r_pass["provenance_valid"] is True
    assert r_pass["evaluation_status"] == "passed" and r_pass["approved_as_default"] is True


def test_facts_post_decisions_error_handling_and_run_candidates_contract(monkeypatch):
    srv = _load_server("srv_facts_reg")
    decisions = {}

    monkeypatch.setattr(srv.review, "load_fact_decisions", lambda: dict(decisions))
    monkeypatch.setattr(srv.review, "save_fact_decisions", lambda d: decisions.update(d) or decisions.clear() or decisions.update(d))
    monkeypatch.setattr(srv, "rerun", lambda reason: {"started": False, "queued": False})
    client = TestClient(srv.app, base_url="http://127.0.0.1:8765")

    # Save approved + denied decisions behind Guard
    post = client.post("/api/facts", json={"decisions": {"i_brain": "approved", "i_rules": "denied"}})
    assert post.status_code == 200 and post.json()["saved"] is True
    assert client.get("/api/facts").json()["decisions"] == {"i_brain": "approved", "i_rules": "denied"}

    # Guard enforces JSON Content-Type (415) and Origin (403)
    assert client.post("/api/facts", content="x=1", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/facts", json={"decisions": {}}, headers={"origin": "https://evil.example"}).status_code == 403

    # Storage failure on GET /api/facts returns clean 500 JSON error
    monkeypatch.setattr(srv.review, "load_fact_decisions", lambda: (_ for _ in ()).throw(RuntimeError("store down")))
    err = client.get("/api/facts")
    assert err.status_code == 500 and "decisions" in err.json()["error"]

    # OutputEnvelope preserves fact_model, score, kept, hard-rule vs low_score rejection, and empty candidates
    run_id = "20261206T090000Z"
    env_payload = {
        "run_id": run_id,
        "generated_at": "2026-12-06T09:00:00Z",
        "sources": [],
        "items": [
            {
                "id": "i_brain",
                "source_id": "s1",
                "source_name": "Trade",
                "source_type": "trade_news",
                "source_url": "https://trade.example/1",
                "licence_note": "ok",
                "collected_at": "2026-12-06T09:00:00Z",
                "title": "Expansion",
                "key_facts": ["Atlas opened a new plant in Texas in 2026."],
                "page_fingerprint": "fp1",
                "fact_model": "fact_scorer_v1",
                "fact_candidates": [
                    {"text": "Atlas opened a new plant in Texas in 2026.", "score": 0.91, "kept": True, "reasons": []},
                    {"text": "Why do air compressors matter?", "score": 0.0, "kept": False, "reasons": ["question"]},
                    {"text": "Energy costs rose slowly across the plant.", "score": 0.31, "kept": False, "reasons": ["low_score"]},
                ],
            },
            {
                "id": "i_rules",
                "source_id": "s2",
                "source_name": "Rules",
                "source_type": "trade_news",
                "source_url": "https://trade.example/2",
                "licence_note": "ok",
                "collected_at": "2026-12-06T09:00:00Z",
                "title": "Rules story",
                "key_facts": ["Sullair launched a new portable compressor in 2026."],
                "page_fingerprint": "fp2",
                "fact_model": None,
                "fact_candidates": [],
            },
        ],
    }
    monkeypatch.setattr(srv, "storage", SimpleNamespace(read_json=lambda path: env_payload))
    srv._envelopes.pop(run_id, None)
    run_res = client.get(f"/api/runs/{run_id}")
    assert run_res.status_code == 200
    by_id = {it["id"]: it for it in run_res.json()["items"]}
    assert by_id["i_brain"]["fact_model"] == "fact_scorer_v1"
    assert by_id["i_brain"]["fact_candidates"][1]["reasons"] == ["question"]
    assert by_id["i_brain"]["fact_candidates"][2]["reasons"] == ["low_score"]
    assert by_id["i_rules"]["fact_model"] is None and by_id["i_rules"]["fact_candidates"] == []
