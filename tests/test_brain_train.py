"""Training script (atlas/brain/train.py), run offline with the hashing stand-in for the embedding."""
import json
from pathlib import Path

import joblib
import numpy as np
import pytest

from atlas.brain import embed as E
from atlas.brain import train as T

ROOT = Path(__file__).resolve().parents[1]
CARD_FIELDS = {"model", "dataset_id", "counts_per_origin", "train_used", "embedding", "threshold", "target_precision",
               "target_precision_reached", "validation", "classifier", "trained_at", "git_commit", "seeds"}


@pytest.fixture(autouse=True)
def hashing_backend():
    E.use_backend("hashing")
    yield
    E.use_backend("real")


def _fake_dataset(tmp_path: Path) -> Path:
    """Synthetic items as train (weight 1) plus 'real' items as train and test, the shape of parent4.md 6.3."""
    syn = json.loads((ROOT / "data" / "brain" / "synthetic.json").read_text(encoding="utf-8"))["items"][::3]
    fx = json.loads((ROOT / "tests" / "fixtures" / "brain_examples.json").read_text(encoding="utf-8"))["items"]
    items = [{**it, "split": "train", "weight": 1.0, "source_id": f"synthetic:{it['style']}", "company": None,
              "agreement": "single"} for it in syn]
    for n, it in enumerate(fx):
        items.append({"id": it["id"], "text": it["text"], "label": it["label"], "bad_reason": it["bad_reason"],
                      "origin": "real", "split": "test" if n % 3 == 0 else "train", "weight": 3.0,
                      "source_id": f"src_{n % 4}", "company": None, "agreement": "unanimous"})
    items.append({"id": "r_unsure", "text": "Something unclear happened.", "label": "unsure", "bad_reason": None,
                  "origin": "real", "split": "train", "weight": 3.0, "source_id": "src_0", "company": None,
                  "agreement": "single"})
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps({"dataset_id": "ds_test", "items": items}), encoding="utf-8")
    return path


def test_missing_dataset_is_a_clear_error(tmp_path):
    with pytest.raises(T.DatasetError, match="dataset not found"):
        T.train(dataset=tmp_path / "nope.json", out=tmp_path / "w")
    assert T.main(["--dataset", str(tmp_path / "nope.json"), "--out", str(tmp_path / "w")]) == 2


def test_test_items_never_fitted_and_predictions_cover_everything(tmp_path):
    path = _fake_dataset(tmp_path)
    T.train(dataset=path, out=tmp_path / "w", predictions_dir=tmp_path / "pred")
    data = json.loads(path.read_text())["items"]
    test_ids = {it["id"] for it in data if it["split"] == "test"}
    assert test_ids and not test_ids & set(T.FIT_IDS)
    assert "r_unsure" not in T.FIT_IDS
    pred = json.loads((tmp_path / "pred" / "fact_scorer_v1.json").read_text())
    assert pred["model"] == "fact_scorer_v1" and pred["dataset_id"] == "ds_test" and pred["trained_at"]
    card = json.loads((tmp_path / "w" / "fact_scorer_v1.json").read_text())
    assert "real train sentences" in card["validation"]["how"]           # threshold read on real sentences only
    from atlas.models import PredictionsFile
    PredictionsFile.model_validate(pred)
    assert {p["id"] for p in pred["items"]} == {it["id"] for it in data}
    for p in pred["items"]:
        assert 0.0 <= p["score"] <= 1.0 and isinstance(p["keep"], bool)
        assert p["keep"] == (p["reasons"] == [])


def test_same_seed_same_weights(tmp_path):
    a = T.train(synthetic_only=True, out=tmp_path / "a")
    b = T.train(synthetic_only=True, out=tmp_path / "b")
    wa = joblib.load(tmp_path / "a" / "fact_scorer_v1.joblib")
    wb = joblib.load(tmp_path / "b" / "fact_scorer_v1.joblib")
    X = np.random.RandomState(0).rand(5, len(wa["scaler"].mean_)).astype(np.float32)
    pa = wa["classifier"].predict_proba(wa["scaler"].transform(X))
    pb = wb["classifier"].predict_proba(wb["scaler"].transform(X))
    assert np.array_equal(pa, pb)
    assert a["threshold"] == b["threshold"] and a["classifier"]["C"] == b["classifier"]["C"]


def test_model_card_has_every_field(tmp_path):
    card = T.train(synthetic_only=True, out=tmp_path / "w")
    on_disk = json.loads((tmp_path / "w" / "fact_scorer_v1.json").read_text())
    assert CARD_FIELDS <= set(on_disk)
    assert on_disk == json.loads(json.dumps(card))
    assert card["embedding"]["name"] == E.model_info()["name"]
    assert card["dataset_id"] == "synthetic_v1"
    assert 0.0 < card["threshold"] <= 1.0


def test_synthetic_only_writes_no_predictions(tmp_path):
    T.train(synthetic_only=True, out=tmp_path / "w", predictions_dir=tmp_path / "pred")
    assert not (tmp_path / "pred").exists()


def test_pick_threshold_is_the_smallest_reaching_target():
    y = np.array([1, 1, 1, 0, 1, 0, 0])
    s = np.array([0.9, 0.8, 0.7, 0.65, 0.6, 0.3, 0.2])
    t, ok = T.pick_threshold(y, s, 0.80)
    assert ok and t == 0.6                 # keeps 5 with 4 good: precision 0.8
    t, ok = T.pick_threshold(np.array([0, 0]), np.array([0.9, 0.8]), 0.9)
    assert not ok and t == 0.5
