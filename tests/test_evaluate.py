"""Offline tests for atlas/brain/evaluate.py (Task P3)."""
import json
from pathlib import Path

import joblib
import pytest

from atlas.brain import embed as E
from atlas.brain import evaluate as EV
from atlas.brain import train as T


def _ds_item(
    item_id: str,
    *,
    label: str = "good",
    bad_reason: str | None = None,
    origin: str = "real",
    split: str = "test",
    weight: float = 3.0,
    source_id: str = "src_a",
    text: str = "Atlas Copco opened a new compressor plant in Texas in 2026.",
) -> dict:
    return {
        "id": item_id,
        "text": text,
        "label": label,
        "bad_reason": bad_reason,
        "origin": origin,
        "split": split,
        "weight": weight,
        "source_id": source_id,
        "company": None,
        "agreement": "unanimous",
    }


def _hand_fixture() -> tuple[dict, dict]:
    """8 test items + 1 synthetic train item; test confusion: TP=3, FP=1, FN=1, TN=3."""
    dataset = {
        "dataset_id": "ds_hand",
        "built_at": "2026-12-06T00:00:00Z",
        "guide_version": 1,
        "counts": {"train": 1, "test": 8, "real": 8, "synthetic": 1},
        "items": [
            _ds_item("t1", label="good", source_id="src_a"),
            _ds_item("t2", label="good", source_id="src_a"),
            _ds_item("t3", label="good", source_id="src_b"),
            _ds_item("t4", label="good", source_id="src_b"),
            _ds_item("t5", label="bad", bad_reason="advertising", source_id="src_a"),
            _ds_item("t6", label="bad", bad_reason="no_detail", source_id="src_b"),
            _ds_item("t7", label="bad", bad_reason="no_detail", source_id="src_c"),
            _ds_item("t8", label="bad", bad_reason="question", source_id="src_c"),
            # Train-only synthetic item must be ignored when split="test"
            _ds_item("syn_1", label="good", origin="synthetic", split="train", weight=1.0, source_id="synthetic:event"),
        ],
    }
    predictions = {
        "model": "fact_scorer_v1",
        "threshold": 0.6,
        "items": [
            {"id": "t1", "score": 0.91, "keep": True, "reasons": []},          # TP
            {"id": "t2", "score": 0.80, "keep": True, "reasons": []},          # TP
            {"id": "t3", "score": 0.72, "keep": True, "reasons": []},          # TP
            {"id": "t4", "score": 0.40, "keep": False, "reasons": ["low_score"]},  # FN
            {"id": "t5", "score": 0.65, "keep": True, "reasons": []},          # FP (advertising)
            {"id": "t6", "score": 0.10, "keep": False, "reasons": ["low_score"]},  # TN (no_detail)
            {"id": "t7", "score": 0.15, "keep": False, "reasons": ["low_score"]},  # TN (no_detail)
            {"id": "t8", "score": 0.00, "keep": False, "reasons": ["question"]},   # TN (question)
            {"id": "syn_1", "score": 0.99, "keep": True, "reasons": []},       # ignored on split="test"
        ],
    }
    return predictions, dataset


def test_hand_calculated_metrics_confusion_per_class_bad_reason_and_source():
    preds, ds = _hand_fixture()
    rep = EV.evaluate(preds, ds, split="test")

    assert rep["dataset_id"] == "ds_hand"
    assert rep["model"] == "fact_scorer_v1"
    assert rep["split"] == "test"
    assert rep["threshold"] == 0.6
    assert rep["n"] == 8 and rep["good_support"] == 4 and rep["bad_support"] == 4
    assert rep["origins"] == {"real": 8}

    # TP=3, FP=1, TN=3, FN=1 => P=0.75, R=0.75, F1=0.75, Acc=0.75
    assert rep["confusion"] == {"tp": 3, "fp": 1, "tn": 3, "fn": 1}
    assert rep["precision"] == 0.75
    assert rep["recall"] == 0.75
    assert rep["f1"] == 0.75
    assert rep["accuracy"] == 0.75
    assert rep["per_class"]["good"] == {"precision": 0.75, "recall": 0.75, "f1": 0.75, "support": 4}
    assert rep["per_class"]["bad"] == {"precision": 0.75, "recall": 0.75, "f1": 0.75, "support": 4}
    assert rep["weighted"]["weights_uniform"] is True
    assert rep["weighted"]["precision"] == 0.75

    # Per bad_reason rejection recall
    assert rep["per_bad_reason"]["advertising"] == {"total": 1, "rejected": 0, "kept_fp": 1, "rejection_recall": 0.0}
    assert rep["per_bad_reason"]["no_detail"] == {"total": 2, "rejected": 2, "kept_fp": 0, "rejection_recall": 1.0}
    assert rep["per_bad_reason"]["question"] == {"total": 1, "rejected": 1, "kept_fp": 0, "rejection_recall": 1.0}

    # Per source: src_c has 0 good examples so precision/recall/f1 stay None cleanly
    assert rep["per_source"]["src_a"]["precision"] == round(2 / 3, 4)
    assert rep["per_source"]["src_a"]["recall"] == 1.0
    assert rep["per_source"]["src_b"]["precision"] == 1.0
    assert rep["per_source"]["src_b"]["recall"] == 0.5
    assert rep["per_source"]["src_c"]["precision"] is None
    assert rep["per_source"]["src_c"]["recall"] is None
    assert rep["per_source"]["src_c"]["accuracy"] == 1.0

    # Privacy-safe error records list IDs only (no text field leaked)
    assert rep["errors"]["false_positive_count"] == 1
    assert rep["errors"]["false_positives"][0]["id"] == "t5"
    assert "text" not in rep["errors"]["false_positives"][0]
    assert rep["errors"]["false_negative_count"] == 1
    assert rep["errors"]["false_negatives"][0]["id"] == "t4"


def test_bootstrap_confidence_intervals_are_deterministic():
    preds, ds = _hand_fixture()
    a = EV.evaluate(preds, ds, split="test", seed=7)
    b = EV.evaluate(preds, ds, split="test", seed=7)
    assert a["bootstrap"] == b["bootstrap"]
    ci = a["bootstrap"]
    assert ci["resamples"] == 1000 and ci["seed"] == 7
    assert 0.0 <= ci["precision_ci_95"][0] <= ci["precision_ci_95"][1] <= 1.0
    assert 0.0 <= ci["recall_ci_95"][0] <= ci["recall_ci_95"][1] <= 1.0

    # All-rejected predictions should not crash bootstrap (0 predicted keeps)
    all_reject = {
        "model": "strict_model",
        "threshold": 0.99,
        "items": [{"id": p["id"], "score": 0.0, "keep": False, "reasons": ["low_score"]} for p in preds["items"]],
    }
    deg = EV.evaluate(all_reject, ds, split="test", seed=7)
    assert deg["precision"] == 0.0 and deg["bootstrap"]["valid_precision_resamples"] == 0
    assert deg["bootstrap"]["precision_ci_95"] == [0.0, 0.0]
    assert any("0 predicted keeps" in w for w in deg["warnings"])


def test_missing_invalid_empty_and_id_mismatch_errors(tmp_path):
    preds, ds = _hand_fixture()

    # Unknown prediction id absent from dataset
    bad_preds = {**preds, "items": [*preds["items"], {"id": "ghost_99", "score": 0.9, "keep": True, "reasons": []}]}
    with pytest.raises(EV.EvaluatorError, match="ghost_99"):
        EV.evaluate(bad_preds, ds, split="test")

    # Missing test item prediction
    missing_preds = {**preds, "items": [p for p in preds["items"] if p["id"] != "t4"]}
    with pytest.raises(EV.EvaluatorError, match="t4"):
        EV.evaluate(missing_preds, ds, split="test")

    # Empty predictions rejected
    with pytest.raises(EV.EvaluatorError, match="no items"):
        EV.evaluate({"model": "m", "threshold": 0.5, "items": []}, ds, split="test")

    # Test split cannot hold non-real items
    syn_in_test = {
        **ds,
        "items": [*ds["items"], _ds_item("syn_leak", label="good", origin="synthetic", split="test", weight=1.0)],
    }
    syn_preds = {**preds, "items": [*preds["items"], {"id": "syn_leak", "score": 0.8, "keep": True, "reasons": []}]}
    with pytest.raises(EV.EvaluatorError, match="syn_leak"):
        EV.evaluate(syn_preds, syn_in_test, split="test")

    # Malformed or missing CLI dataset
    bad_ds = tmp_path / "bad.json"
    bad_ds.write_text("{not json", encoding="utf-8")
    p_file = tmp_path / "p.json"
    p_file.write_text(json.dumps(preds), encoding="utf-8")
    assert EV.main(["--dataset", str(tmp_path / "missing.json"), "--predictions", str(p_file)]) == 2
    assert EV.main(["--dataset", str(bad_ds), "--predictions", str(p_file)]) == 2


def test_imbalanced_test_set_warns_and_handles_mixed_train_weights():
    items = [
        _ds_item(f"g_{i}", label="good", origin="real", split="test", weight=3.0, source_id="s1")
        for i in range(6)
    ] + [
        _ds_item(f"b_{i}", label="bad", bad_reason="no_detail", origin="real", split="test", weight=3.0, source_id=f"s{i % 3 + 2}")
        for i in range(150)
    ] + [
        _ds_item("tr_r", label="good", origin="real", split="train", weight=3.0, source_id="s_train"),
        _ds_item("tr_s", label="bad", bad_reason="off_topic", origin="synthetic", split="train", weight=1.0, source_id="synthetic:off_topic"),
    ]
    ds = {"dataset_id": "ds_imb", "built_at": "t", "guide_version": 1, "counts": {"train": 2, "test": 156, "real": 157, "synthetic": 1}, "items": items}
    preds = {
        "model": "m",
        "threshold": 0.5,
        "items": [{"id": f"g_{i}", "score": 0.8, "keep": i < 4, "reasons": [] if i < 4 else ["low_score"]} for i in range(6)]
        + [{"id": f"b_{i}", "score": 0.1, "keep": i < 2, "reasons": [] if i < 2 else ["low_score"]} for i in range(150)]
        + [{"id": "tr_r", "score": 0.9, "keep": True, "reasons": []}, {"id": "tr_s", "score": 0.9, "keep": True, "reasons": []}],
    }
    rep = EV.evaluate(preds, ds, split="test")
    assert rep["n"] == 156 and rep["good_support"] == 6 and rep["bad_support"] == 150
    assert any("only 6 good example" in w for w in rep["warnings"])
    assert rep["weighted"]["weights_uniform"] is True

    # On train split with mixed weights (3.0 real TP vs 1.0 synthetic FP): weighted precision = 3 / (3 + 1) = 0.75 != unweighted 0.5
    tr_rep = EV.evaluate(preds, ds, split="train")
    assert tr_rep["weighted"]["weights_uniform"] is False
    assert tr_rep["precision"] == 0.5
    assert tr_rep["weighted"]["precision"] == 0.75


def test_score_with_model_and_missing_or_incompatible_weights(tmp_path):
    E.use_backend("hashing")
    try:
        # Build small offline dataset in exact format expected by atlas.brain.train
        syn = json.loads((Path(__file__).resolve().parents[1] / "data" / "brain" / "synthetic.json").read_text(encoding="utf-8"))["items"][::6]
        fx = json.loads((Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "brain_examples.json").read_text(encoding="utf-8"))["items"][:12]
        items = [
            {**it, "split": "train", "weight": 1.0, "source_id": f"synthetic:{it['style']}", "company": None, "agreement": "single"}
            for it in syn
        ]
        for n, it in enumerate(fx):
            items.append({
                "id": it["id"], "text": it["text"], "label": it["label"], "bad_reason": it["bad_reason"],
                "origin": "real", "split": "test" if n < 4 else "train", "weight": 3.0,
                "source_id": f"src_{n % 2}", "company": None, "agreement": "unanimous",
            })
        ds = {"dataset_id": "ds_mini", "built_at": "t", "guide_version": 1, "counts": {}, "items": items}
        ds_path = tmp_path / "dataset.json"
        ds_path.write_text(json.dumps(ds), encoding="utf-8")

        card = T.train(dataset=ds_path, out=tmp_path / "weights", predictions_dir=None)
        w_path = tmp_path / "weights" / "fact_scorer_v1.joblib"

        preds_default, meta = EV.score_with_model(ds, weights_path=w_path, split="test")
        assert meta["trained_dataset_id"] == "ds_mini"
        assert pytest.approx(preds_default["threshold"], abs=1e-4) == card["threshold"]
        assert {p["id"] for p in preds_default["items"]} == {it["id"] for it in items if it["split"] == "test"}

        # Threshold override forces all items below 0.999999 to be rejected (unless already hard-rejected)
        preds_hi, _ = EV.score_with_model(ds, weights_path=w_path, split="test", threshold=0.999999)
        rep_hi = EV.evaluate(preds_hi, ds, split="test")
        assert rep_hi["threshold"] == 0.999999
        assert rep_hi["predicted_keep"] <= len([p for p in preds_default["items"] if p["keep"]])

        # Missing weights error clearly
        with pytest.raises(EV.EvaluatorError, match="not found"):
            EV.score_with_model(ds, weights_path=tmp_path / "missing.joblib", split="test")
        assert EV.main(["--dataset", str(ds_path), "--weights", str(tmp_path / "missing.joblib")]) == 2

        # Mismatched embedder name inside bundle fails clearly
        bad_bundle = joblib.load(w_path)
        bad_bundle["embedding"] = {"name": "other-model"}
        bad_w = tmp_path / "bad_emb.joblib"
        joblib.dump(bad_bundle, bad_w)
        with pytest.raises(EV.EvaluatorError, match="embedding"):
            EV.score_with_model(ds, weights_path=bad_w, split="test")
    finally:
        E.use_backend("real")


def test_baseline_predictions_and_cli_with_excluded_unsure_item(tmp_path):
    pool = {
        "pool_id": "pool_1",
        "created_at": "2026-12-06T00:00:00Z",
        "guide_version": 1,
        "items": [
            {"id": "r1", "text": "Siemens Energy invested $50M in Houston in 2026.", "source_id": "s1", "article_url": "https://e.com/1", "article_title": "t1", "group": "kept_by_rules", "kept_by_rules": True, "rank_by_rules": 1, "assigned_to": "parth"},
            {"id": "r2", "text": "Explore our compressor options today.", "source_id": "s1", "article_url": "https://e.com/2", "article_title": "t2", "group": "rejected_by_rules", "kept_by_rules": False, "rank_by_rules": 2, "assigned_to": "parth"},
            {"id": "r3", "text": "Unsure item excluded from dataset.", "source_id": "s1", "article_url": "https://e.com/3", "article_title": "t3", "group": "rejected_by_rules", "kept_by_rules": False, "rank_by_rules": 3, "assigned_to": "nikhil"},
        ],
    }
    base = EV.baseline_predictions(pool)
    assert base["model"] == "rules_baseline"
    assert [(x["id"], x["keep"], x["score"]) for x in base["items"]] == [
        ("r1", True, 1.0),
        ("r2", False, 0.0),
        ("r3", False, 0.0),
    ]

    ds = {
        "dataset_id": "ds_b",
        "built_at": "t",
        "guide_version": 1,
        "counts": {"train": 0, "test": 2, "real": 2, "synthetic": 0},
        "items": [
            _ds_item("r1", label="good", source_id="s1"),
            _ds_item("r2", label="bad", bad_reason="how_to_advice", source_id="s1"),
        ],
    }
    pool_p = tmp_path / "pool.json"
    ds_p = tmp_path / "ds.json"
    doc_p = tmp_path / "brain_results.md"
    out_j = tmp_path / "report.json"
    pool_p.write_text(json.dumps(pool), encoding="utf-8")
    ds_p.write_text(json.dumps(ds), encoding="utf-8")

    rc = EV.main(["--baseline", str(pool_p), "--dataset", str(ds_p), "--write-doc", str(doc_p), "--out-json", str(out_j)])
    assert rc == 0
    saved = json.loads(out_j.read_text(encoding="utf-8"))
    assert saved["baseline"]["excluded_pool_ids"] == ["r3"]
    assert saved["baseline"]["precision"] == 1.0 and saved["baseline"]["recall"] == 1.0
    md = doc_p.read_text(encoding="utf-8")
    assert "PENDING" in md and "ds_b" in md and "Siemens Energy" not in md


def test_verdict_sentence_both_cases_and_write_doc(tmp_path):
    base = {"precision": 0.70, "recall": 0.80}
    pass_model = {"precision": 0.92, "recall": 0.75}   # beats precision; recall drop == 0.05 (within tolerance)
    fail_prec = {"precision": 0.70, "recall": 0.90}    # does not beat precision strictly
    fail_rec = {"precision": 0.95, "recall": 0.74}     # recall drop 0.06 > 0.05

    assert EV.verdict_sentence(pass_model, base) == (True, EV.VERDICT_PASS)
    assert EV.verdict_sentence(fail_prec, base) == (False, EV.VERDICT_FAIL)
    assert EV.verdict_sentence(fail_rec, base) == (False, EV.VERDICT_FAIL)

    preds, ds = _hand_fixture()
    pool = {
        "pool_id": "pool_hand",
        "created_at": "t",
        "guide_version": 1,
        "items": [
            {"id": it["id"], "text": it["text"], "source_id": it["source_id"], "article_url": "https://e.com", "article_title": "t",
             "group": "kept_by_rules" if i % 2 == 0 else "rejected_by_rules", "kept_by_rules": (i % 2 == 0), "rank_by_rules": i + 1, "assigned_to": "parth"}
            for i, it in enumerate(ds["items"]) if it["split"] == "test"
        ],
    }
    p_path = tmp_path / "preds.json"
    ds_path = tmp_path / "ds.json"
    pool_path = tmp_path / "pool.json"
    doc_path = tmp_path / "brain_results.md"
    p_path.write_text(json.dumps(preds), encoding="utf-8")
    ds_path.write_text(json.dumps(ds), encoding="utf-8")
    pool_path.write_text(json.dumps(pool), encoding="utf-8")

    assert EV.main(["--predictions", str(p_path), "--baseline", str(pool_path), "--dataset", str(ds_path), "--write-doc", str(doc_path)]) == 0
    md = doc_path.read_text(encoding="utf-8")
    assert "the model beats the rules on precision with recall within 0.05, so it becomes the default" in md
    assert "Precision (`good` class)" in md and "Rejection Recall by `bad_reason`" in md and "Per-Source Breakdown" in md
