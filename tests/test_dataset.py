"""Tests for atlas.brain.dataset (Stage 4, P2 + P4). Offline only, using synthetic fixtures and tmp_path."""
import json
from pathlib import Path

import pytest

from atlas.brain import dataset as D
from atlas.brain import embed as E
from atlas.brain import train as T
from atlas.models import DatasetFile

ROOT = Path(__file__).resolve().parents[1]
LABELLERS = ("nikhil", "ragini", "sachi", "parth")


class FakeStore:
    def __init__(self):
        self.files = {}

    def read_json(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return json.loads(json.dumps(self.files[path]))

    def read_json_or_none(self, path):
        return json.loads(json.dumps(self.files[path])) if path in self.files else None

    def write_json(self, path, obj):
        self.files[path] = json.loads(json.dumps(obj))

    def list_dir(self, path=""):
        prefix = path.rstrip("/") + "/"
        return [k[len(prefix):] for k in self.files if k.startswith(prefix)]


def _make_pool(n_shared=6, n_unique=24):
    """Build a multi-source, multi-group pool across 4 sources and 4 labellers."""
    sources = ["src_a", "src_b", "src_c", "src_d"]
    groups = ["kept_by_rules", "borderline", "rejected_by_rules"]
    items = []
    idx = 1
    for i in range(n_shared):
        src = sources[i % len(sources)]
        grp = groups[i % len(groups)]
        items.append({
            "id": f"r_{idx:04d}",
            "text": f"Acme Compressors launched model X{idx} delivering {100 + idx} cfm in Texas.",
            "source_id": src,
            "article_url": f"https://{src}.example/a{idx}",
            "article_title": f"Article {idx}",
            "company": "Acme Compressors",
            "group": grp,
            "kept_by_rules": grp == "kept_by_rules",
            "rank_by_rules": 1 if grp == "kept_by_rules" else None,
            "shared": True,
            "assigned_to": "all",
        })
        idx += 1
    for i in range(n_unique):
        src = sources[i % len(sources)]
        grp = groups[i % len(groups)]
        who = LABELLERS[i % len(LABELLERS)]
        items.append({
            "id": f"r_{idx:04d}",
            "text": f"Northwind Pumps expanded plant #{idx} with {20 + idx} MW hydrogen unit in Ohio.",
            "source_id": src,
            "article_url": f"https://{src}.example/a{idx}",
            "article_title": f"Article {idx}",
            "company": "Northwind Pumps",
            "group": grp,
            "kept_by_rules": grp == "kept_by_rules",
            "rank_by_rules": 1 if grp == "kept_by_rules" else None,
            "shared": False,
            "assigned_to": who,
        })
        idx += 1
    return {"pool_id": "pool_test01", "created_at": "2026-12-05T10:00:00Z", "guide_version": 1, "items": items}


def _make_labels(pool, overrides=None):
    """Create 4 complete, agreeing LabelsFile dicts with optional {(labeller, item_id): (label, reason)}."""
    overrides = overrides or {}
    by_person = {w: [] for w in LABELLERS}
    for it in pool["items"]:
        targets = LABELLERS if it["assigned_to"] == "all" else (it["assigned_to"],)
        default_good = it["group"] != "rejected_by_rules"
        for w in targets:
            lbl, rsn = overrides.get((w, it["id"]), ("good", None) if default_good else ("bad", "no_detail"))
            by_person[w].append({
                "id": it["id"],
                "label": lbl,
                "bad_reason": rsn,
                "labelled_at": "2026-12-05T12:00:00Z",
            })
    return [
        {
            "labeller": w,
            "pool_id": pool["pool_id"],
            "guide_version": 1,
            "exported_at": "2026-12-05T12:05:00Z",
            "labels": by_person[w],
        }
        for w in LABELLERS
    ]


def _make_synthetic():
    items = []
    for i in range(1, 7):
        items.append({
            "id": f"syn_g_{i:03d}",
            "text": f"Valiant Air launched the V{i}00 oil-free screw compressor at 250 hp in Denver.",
            "label": "good",
            "bad_reason": None,
            "origin": "synthetic",
            "style": "product_launch",
            "hard_negative": False,
        })
    reasons = ["question", "how_to_advice", "advertising", "vague_reference", "off_topic", "no_detail"]
    for i, rsn in enumerate(reasons, 1):
        items.append({
            "id": f"syn_b_{i:03d}",
            "text": f"How can industrial compressors save {i * 10}% energy in your facility?",
            "label": "bad",
            "bad_reason": rsn,
            "origin": "synthetic",
            "style": "general",
            "hard_negative": False,
        })
    return {"version": 1, "items": items}


# ---------- validation & loading ----------

def test_valid_loading_multiple_annotators_and_weights():
    pool = _make_pool()
    labels = _make_labels(pool)
    syn = _make_synthetic()
    ds = D.build_dataset(pool, labels, syn, seed=7)

    DatasetFile.model_validate(ds)
    assert ds["counts"]["real"] == 30
    assert ds["counts"]["synthetic"] == 12
    assert ds["counts"]["train"] + ds["counts"]["test"] == len(ds["items"])

    for it in ds["items"]:
        if it["origin"] == "real":
            assert it["weight"] == 3.0
        elif it["origin"] == "synthetic":
            assert it["weight"] == 1.0
            assert it["split"] == "train"


def test_missing_label_file_cli_errors_clearly(tmp_path, capsys):
    pool_p = tmp_path / "pool.json"
    syn_p = tmp_path / "syn.json"
    pool_p.write_text(json.dumps(_make_pool()), encoding="utf-8")
    syn_p.write_text(json.dumps(_make_synthetic()), encoding="utf-8")

    code = D.main(
        ["--pool", str(pool_p), "--labels", str(tmp_path / "missing_nikhil.json"), "--synthetic", str(syn_p)],
        store=FakeStore(),
    )
    assert code == 1
    assert "missing_nikhil.json" in capsys.readouterr().err


@pytest.mark.parametrize("mutator,expected", [
    (lambda lf: lf[0]["labels"][0].update(label="great"), "invalid label"),
    (lambda lf: lf[0]["labels"][0].update(label="bad", bad_reason=None), "requires one of"),
    (lambda lf: lf[0]["labels"][0].update(label="good", bad_reason="question"), "must be null"),
    (lambda lf: lf[0].update(pool_id="wrong_pool"), "pool_id"),
    (lambda lf: lf[0]["labels"][0].update(id="r_9999"), "does not exist in pool"),
    (lambda lf: lf[0]["labels"].append({"id": "r_0008", "label": "good", "bad_reason": None, "labelled_at": "t"}), "assigned to"),
    (lambda lf: lf[0]["labels"].append(dict(lf[0]["labels"][0])), "duplicate annotation"),
])
def test_invalid_label_values_and_duplicates_raise_clear_errors(mutator, expected):
    pool = _make_pool()
    labels = _make_labels(pool)
    mutator(labels)
    with pytest.raises(D.DatasetBuildError, match=expected):
        D.build_dataset(pool, labels, _make_synthetic())


def test_duplicate_labeller_file_raises():
    pool = _make_pool()
    labels = _make_labels(pool)
    with pytest.raises(D.DatasetBuildError, match="duplicate label file"):
        D.build_dataset(pool, [labels[0], labels[0]], _make_synthetic())


# ---------- resolution, ties, unsure, agreement & kappa ----------

def test_majority_tie_unsure_and_unequal_coverage_handling():
    pool = _make_pool(n_shared=4, n_unique=8)
    overrides = {
        # r_0001: 3 good, 1 bad -> majority good
        ("parth", "r_0001"): ("bad", "no_detail"),
        # r_0002: 2 good, 2 bad -> tie (excluded)
        ("nikhil", "r_0002"): ("good", None),
        ("ragini", "r_0002"): ("good", None),
        ("sachi", "r_0002"): ("bad", "advertising"),
        ("parth", "r_0002"): ("bad", "no_detail"),
        # r_0003: 1 good, 3 unsure -> <2 non-unsure (excluded)
        ("nikhil", "r_0003"): ("good", None),
        ("ragini", "r_0003"): ("unsure", None),
        ("sachi", "r_0003"): ("unsure", None),
        ("parth", "r_0003"): ("unsure", None),
        # r_0005: unique to nikhil -> unsure (excluded)
        ("nikhil", "r_0005"): ("unsure", None),
    }
    labels = _make_labels(pool, overrides)
    # Unequal coverage: omit parth's file entirely (only 3 annotators present; parth unique items unlabelled)
    three_files = [lf for lf in labels if lf["labeller"] != "parth"]
    # Adjust r_0001/r_0002 for 3 annotators: r_0001 has 2 good + 1 unsure? No: nikhil/ragini/sachi all default good on r_0001 -> unanimous
    # Wait: test with all 4 files first for tie/majority/unsure, then 2 files for unequal coverage!
    ds, summary = D.build_dataset_with_report(pool, labels, _make_synthetic(), seed=7)
    by_id = {it["id"]: it for it in ds["items"]}

    assert by_id["r_0001"]["label"] == "good" and by_id["r_0001"]["agreement"] == "majority"
    assert "r_0002" not in by_id
    assert "r_0003" not in by_id
    assert "r_0005" not in by_id
    assert summary["excluded_counts"]["tie"] == 1
    assert summary["excluded_counts"]["insufficient_non_unsure"] == 1
    assert summary["excluded_counts"]["unsure"] == 1

    # Unequal coverage: pass only nikhil and ragini; sachi & parth unique items counted as unlabelled
    two_files = labels[:2]
    ds2, sum2 = D.build_dataset_with_report(pool, two_files, _make_synthetic(), seed=7)
    assert sum2["excluded_counts"]["unlabelled"] == 4
    assert ds2["counts"]["real"] < ds["counts"]["real"]


def test_hand_calculated_agreement_and_cohens_kappa():
    """Verify exact percentage agreement and Cohen's kappa against manual arithmetic.

    10 shared items labelled by nikhil and sachi:
      n_gg = 4, n_bb = 3, n_gb = 2, n_bg = 1  -> total n = 10
      p_o = (4 + 3) / 10 = 0.70 (70.0%)
      p_nikhil_good = (4 + 2) / 10 = 0.60, p_nikhil_bad = 0.40
      p_sachi_good  = (4 + 1) / 10 = 0.50, p_sachi_bad  = 0.50
      p_e = 0.60*0.50 + 0.40*0.50 = 0.30 + 0.20 = 0.50
      kappa = (0.70 - 0.50) / (1.0 - 0.50) = 0.40
    """
    pool = _make_pool(n_shared=10, n_unique=0)
    pair_votes = [
        ("good", "good"), ("good", "good"), ("good", "good"), ("good", "good"),
        ("bad", "bad"), ("bad", "bad"), ("bad", "bad"),
        ("good", "bad"), ("good", "bad"),
        ("bad", "good"),
    ]
    overrides = {}
    for it, (ln, ls) in zip(pool["items"], pair_votes):
        overrides[("nikhil", it["id"])] = (ln, None if ln == "good" else "no_detail")
        overrides[("sachi", it["id"])] = (ls, None if ls == "good" else "no_detail")
    all_four = _make_labels(pool, overrides)
    report = D.agreement_report(pool, [all_four[0], all_four[2]])

    pair = report["pairs"][0]
    assert pair["compared"] == 10
    assert pair["agreed"] == 7
    assert pair["agreement"] == pytest.approx(0.70)
    assert pair["percent_agreement"] == pytest.approx(70.0)
    assert pair["cohens_kappa"] == pytest.approx(0.40)
    assert report["needs_relabel"] is True  # 30% disagreement > 20%


def test_insufficient_overlap_does_not_invent_agreement_or_kappa():
    pool = _make_pool(n_shared=2, n_unique=4)
    labels = _make_labels(pool)
    # Mark both shared items unsure for sachi -> 0 comparable overlap with nikhil
    for e in labels[2]["labels"]:
        if e["id"] in ("r_0001", "r_0002"):
            e["label"] = "unsure"
            e["bad_reason"] = None
    report = D.agreement_report(pool, [labels[0], labels[2]])
    pair = report["pairs"][0]
    assert pair["compared"] == 0
    assert pair["agreement"] is None
    assert pair["percent_agreement"] is None
    assert pair["cohens_kappa"] is None
    assert "insufficient" in pair["note"]


def test_disagreement_above_20_percent_triggers_cli_exit_code_2(tmp_path, capsys):
    pool = _make_pool(n_shared=5, n_unique=12)
    # Disagree on 2 of 5 shared items = 40% > 20% (r_0001 and r_0002 default to 'good')
    overrides = {
        ("parth", "r_0001"): ("bad", "no_detail"),
        ("parth", "r_0002"): ("bad", "advertising"),
    }
    labels = _make_labels(pool, overrides)
    pool_p = tmp_path / "pool.json"
    syn_p = tmp_path / "syn.json"
    pool_p.write_text(json.dumps(pool), encoding="utf-8")
    syn_p.write_text(json.dumps(_make_synthetic()), encoding="utf-8")
    l_paths = []
    for lf in labels:
        p = tmp_path / f"labels_{lf['labeller']}.json"
        p.write_text(json.dumps(lf), encoding="utf-8")
        l_paths.append(str(p))

    store = FakeStore()
    code = D.main(
        ["--pool", str(pool_p), "--labels", *l_paths, "--synthetic", str(syn_p), "--out", "labelling/dataset.json"],
        store=store,
    )
    err = capsys.readouterr().err
    assert code == 2
    assert "fix the guide and relabel these" in err
    assert store.read_json_or_none("labelling/dataset.json") is None


# ---------- splitting, holdout, leakage, determinism, decisions ----------

def test_deterministic_whole_source_holdout_stratified_and_zero_leakage():
    pool = _make_pool(n_shared=8, n_unique=24)
    labels = _make_labels(pool)
    syn = _make_synthetic()

    ds1, sum1 = D.build_dataset_with_report(pool, labels, syn, seed=7)
    ds2, sum2 = D.build_dataset_with_report(pool, labels, syn, seed=7)

    assert ds1["dataset_id"] == ds2["dataset_id"]
    assert [(i["id"], i["split"]) for i in ds1["items"]] == [(i["id"], i["split"]) for i in ds2["items"]]

    test_items = [it for it in ds1["items"] if it["split"] == "test"]
    train_real = [it for it in ds1["items"] if it["split"] == "train" and it["origin"] == "real"]
    assert test_items and train_real
    assert all(it["origin"] == "real" for it in test_items)

    test_sources = {it["source_id"] for it in test_items}
    train_sources = {it["source_id"] for it in train_real}
    assert len(test_sources) >= 2
    assert test_sources.isdisjoint(train_sources)  # zero sentence/source leakage

    # Stratification check: every group present in both train and test real items
    group_by_id = {it["id"]: it["group"] for it in pool["items"]}
    assert {group_by_id[it["id"]] for it in test_items} == {"kept_by_rules", "borderline", "rejected_by_rules"}
    assert {group_by_id[it["id"]] for it in train_real} == {"kept_by_rules", "borderline", "rejected_by_rules"}
    assert sum1["test_sources"] == sum2["test_sources"]


def test_fails_clearly_when_too_few_sources_for_holdout():
    pool = _make_pool(n_shared=2, n_unique=4)
    for it in pool["items"]:
        it["source_id"] = "only_one_source" if it["id"] in ("r_0001", "r_0002", "r_0003") else "second_source"
    labels = _make_labels(pool)
    with pytest.raises(D.DatasetBuildError, match="at least 3 distinct source_id"):
        D.build_dataset(pool, labels, _make_synthetic())


def test_include_decisions_via_cli_and_repeated_builds(tmp_path):
    pool = _make_pool(n_shared=4, n_unique=12)
    labels = _make_labels(pool)
    syn = _make_synthetic()

    store = FakeStore()
    store.write_json("labelling/pool_real.json", pool)
    store.write_json("settings/fact_decisions.json", {"item_1": "approved", "item_2": "denied", "item_dup": "approved"})
    store.write_json("output/poc_20261205T100000Z.json", {
        "run_id": "20261205T100000Z",
        "items": [
            {"id": "item_1", "source_id": "src_a", "company": "Sullair", "key_facts": ["Sullair opened a 40,000 sq ft plant in Indiana."]},
            {"id": "item_2", "source_id": "src_b", "company": "Kaeser", "key_facts": ["Learn how Kaeser dryers save air."]},
            # Duplicate of real sentence r_0001 must not be duplicated in decisions
            {"id": "item_dup", "source_id": "src_a", "company": "Acme", "key_facts": [pool["items"][0]["text"]]},
        ],
    })

    syn_p = tmp_path / "syn.json"
    syn_p.write_text(json.dumps(syn), encoding="utf-8")
    l_paths = []
    for lf in labels:
        p = tmp_path / f"labels_{lf['labeller']}.json"
        p.write_text(json.dumps(lf), encoding="utf-8")
        l_paths.append(str(p))

    argv = ["--pool", "labelling/pool_real.json", "--labels", *l_paths, "--synthetic", str(syn_p), "--out", "labelling/dataset.json", "--include-decisions"]
    assert D.main(argv, store=store) == 0
    first = store.read_json("labelling/dataset.json")
    assert D.main(argv, store=store) == 0
    second = store.read_json("labelling/dataset.json")
    assert first["dataset_id"] == second["dataset_id"]
    assert [(i["id"], i["split"], i["weight"]) for i in first["items"]] == [(i["id"], i["split"], i["weight"]) for i in second["items"]]

    dec_items = {it["id"]: it for it in first["items"] if it["origin"] == "decision"}
    assert set(dec_items) == {"dec_item_1", "dec_item_2"}
    assert dec_items["dec_item_1"]["label"] == "good" and dec_items["dec_item_1"]["weight"] == 2.0 and dec_items["dec_item_1"]["split"] == "train"
    assert dec_items["dec_item_2"]["label"] == "bad" and dec_items["dec_item_2"]["bad_reason"] is None and dec_items["dec_item_2"]["split"] == "train"


def test_dataset_is_compatible_with_sachi_train_pipeline(tmp_path):
    """End-to-end check: dataset built by build_dataset trains cleanly with atlas.brain.train (offline hashing)."""
    pool = _make_pool(n_shared=6, n_unique=24)
    labels = _make_labels(pool)
    syn = json.loads((ROOT / "data" / "brain" / "synthetic.json").read_text(encoding="utf-8"))
    # Subsample synthetic deterministically so unit test finishes in <1s
    syn_sub = {"version": 1, "items": syn["items"][::6]}
    ds = D.build_dataset(pool, labels, syn_sub, seed=7)

    ds_path = tmp_path / "dataset.json"
    ds_path.write_text(json.dumps(ds), encoding="utf-8")

    E.use_backend("hashing")
    try:
        card = T.train(dataset=ds_path, out=tmp_path / "weights", predictions_dir=tmp_path / "preds")
    finally:
        E.use_backend("real")

    test_ids = {it["id"] for it in ds["items"] if it["split"] == "test"}
    assert test_ids and not (test_ids & set(T.FIT_IDS))
    assert card["dataset_id"] == ds["dataset_id"]
    preds = json.loads((tmp_path / "preds" / "fact_scorer_v1.json").read_text(encoding="utf-8"))
    assert {p["id"] for p in preds["items"]} == {it["id"] for it in ds["items"]}
