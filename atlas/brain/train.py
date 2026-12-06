"""Trains the fact scorer: frozen sentence embedding + grammar features -> logistic regression.

Owner: Sachi.

    python -m atlas.brain.train --synthetic-only                  # day 1: data/brain/synthetic.json only
    python -m atlas.brain.train                                   # labelling/dataset.json (Parth)
    python -m atlas.brain.train --dataset PATH --include-decisions --out atlas/brain/weights

Writes
    <out>/fact_scorer_v1.joblib        the scaler and the classifier (plain sklearn objects)
    <out>/fact_scorer_v1.json          the model card
    labelling/predictions/fact_scorer_v1.json   scores for every dataset item, train and test (not in --synthetic-only)

The test split is never fitted, tuned or used to pick the threshold: every choice is made on the train split, by
cross-validation grouped by source; the threshold is read on out-of-fold scores of the real train sentences. Same data and seed give the same
weights.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Optional

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL_NAME = "fact_scorer_v1"
DEFAULT_DATASET = ROOT / "labelling" / "dataset.json"
SYNTHETIC = ROOT / "data" / "brain" / "synthetic.json"
DEFAULT_OUT = Path(__file__).resolve().parent / "weights"
PREDICTIONS_DIR = ROOT / "labelling" / "predictions"
SEED = 7
C_GRID = (0.1, 0.3, 1.0, 3.0, 10.0)
TARGET_PRECISION = 0.90
CALIBRATE_MIN_PER_CLASS = 100

FIT_IDS: list[str] = []          # ids of every item the last train() call fitted on (the tests check no test id is here)


class DatasetError(RuntimeError):
    """The dataset is missing or not in the shape of parent4.md 6.3."""


# ---------- data ----------

def load_items(dataset: Optional[Path], synthetic_only: bool, include_decisions: bool) -> tuple[str, list[dict]]:
    if synthetic_only:
        path = SYNTHETIC
        if not path.exists():
            raise DatasetError(f"{path} not found; run python data/brain/make_synthetic.py")
        data = json.loads(path.read_text(encoding="utf-8"))
        items = []
        for it in data["items"]:
            group = it["style"] if it["label"] == "good" else it["bad_reason"]
            items.append({**it, "split": "train", "weight": 1.0, "source_id": f"synthetic:{group}", "company": None})
        return "synthetic_v1", items
    path = Path(dataset or DEFAULT_DATASET)
    if not path.exists():
        raise DatasetError(f"dataset not found: {path}. Parth builds labelling/dataset.json after labelling day; "
                           "until then train with --synthetic-only.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if "items" not in data or "dataset_id" not in data:
        raise DatasetError(f"{path} is not a dataset file (needs dataset_id and items)")
    items = []
    for it in data["items"]:
        missing = {"id", "text", "label", "origin", "split"} - set(it)
        if missing:
            raise DatasetError(f"item {it.get('id')} is missing {sorted(missing)}")
        if it["origin"] == "decision" and not include_decisions:
            continue
        items.append(it)
    return data["dataset_id"], items


def _usable(it: dict) -> bool:
    return it["label"] in ("good", "bad")


def _contexts(items: list[dict]) -> list[dict]:
    return [{"company": it.get("company"), "title": it.get("title")} for it in items]


def build_matrix(texts: list[str], contexts: list[dict]) -> np.ndarray:
    """Embedding (Nikhil's embed) next to the grammar features. Raises EmbeddingUnavailable if the model cannot load."""
    from atlas.brain import embed as E
    from atlas.brain.features import feature_matrix
    if not texts:
        return np.zeros((0, 0), dtype=np.float32)
    return np.hstack([E.embed(texts), feature_matrix(texts, contexts)]).astype(np.float32)


# ---------- model pieces ----------

def _fit(X, y, w, C, seed, calibrate_groups=None):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)
    lr = LogisticRegression(C=C, class_weight="balanced", max_iter=5000, random_state=seed)
    if calibrate_groups is not None:
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.model_selection import GroupKFold
        n = min(5, len(set(calibrate_groups)))
        splits = list(GroupKFold(n_splits=n).split(Xs, y, calibrate_groups))
        clf = CalibratedClassifierCV(lr, method="sigmoid", cv=splits).fit(Xs, y, sample_weight=w)
    else:
        clf = lr.fit(Xs, y, sample_weight=w)
    return scaler, clf


def _proba(scaler, clf, X):
    return clf.predict_proba(scaler.transform(X))[:, 1] if len(X) else np.zeros(0)


def _rule_zeroed(scores: np.ndarray, texts: list[str], contexts: list[dict]) -> np.ndarray:
    from atlas.brain.rules import hard_reject
    out = scores.copy()
    for i, (t, c) in enumerate(zip(texts, contexts)):
        if hard_reject(t, c):
            out[i] = 0.0
    return out


def _metrics(y, keep) -> dict:
    tp = int(np.sum((keep == 1) & (y == 1)))
    fp = int(np.sum((keep == 1) & (y == 0)))
    fn = int(np.sum((keep == 0) & (y == 1)))
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
            "kept": int(keep.sum()), "n": int(len(y))}


def pick_threshold(y: np.ndarray, scores: np.ndarray, target: float = TARGET_PRECISION) -> tuple[float, bool]:
    """Smallest threshold whose precision on (y, scores) is at least `target`. (threshold, reached)."""
    for t in sorted(set(np.round(scores[scores > 0], 6).tolist())):
        keep = scores >= t
        if keep.sum() and _metrics(y, keep.astype(int))["precision"] >= target:
            return float(t), True
    return 0.5, False


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=5).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


# ---------- training ----------

def train(dataset: Optional[Path] = None, synthetic_only: bool = False, include_decisions: bool = False,
          out: Path = DEFAULT_OUT, seed: int = SEED, predictions_dir: Optional[Path] = PREDICTIONS_DIR) -> dict:
    """Train, choose settings and threshold on train only, save weights and card. Returns the model card."""
    import joblib
    from sklearn.model_selection import GroupKFold
    from sklearn.metrics import average_precision_score
    from atlas.brain import embed as E
    from atlas.brain.features import FEATURE_NAMES

    global FIT_IDS
    np.random.seed(seed)
    dataset_id, items = load_items(dataset, synthetic_only, include_decisions)
    train_items = [it for it in items if it["split"] == "train" and _usable(it)]
    test_items = [it for it in items if it["split"] == "test"]
    if any(it.get("origin") != "real" for it in test_items):
        raise DatasetError("test items must all be origin 'real' (parent4.md 6.3)")
    if len({it["label"] for it in train_items}) < 2:
        raise DatasetError("the train split needs both good and bad items")

    texts = [it["text"] for it in train_items]
    ctxs = _contexts(train_items)
    X = build_matrix(texts, ctxs)
    y = np.array([1 if it["label"] == "good" else 0 for it in train_items])
    w = np.array([float(it.get("weight") or 1.0) for it in train_items])
    groups = np.array([it.get("source_id") or "unknown" for it in train_items])
    n_groups = len(set(groups))
    if n_groups < 3:
        raise DatasetError(f"need at least 3 sources in train for grouped cross-validation, found {n_groups}")

    # 1. choose C by cross-validation grouped by source (train only)
    cv = GroupKFold(n_splits=min(5, n_groups))
    cv_scores = {}
    for C in C_GRID:
        folds = []
        for a, b in cv.split(X, y, groups):
            if len(set(y[b])) < 2 or len(set(y[a])) < 2:
                continue
            s, c = _fit(X[a], y[a], w[a], C, seed)
            folds.append(average_precision_score(y[b], _proba(s, c, X[b]), sample_weight=w[b]))
        cv_scores[C] = float(np.mean(folds)) if folds else 0.0
    best_C = max(C_GRID, key=lambda C: (round(cv_scores[C], 6), -C))

    # 2. threshold from out-of-fold scores: each train item is scored by a model that never saw its source.
    #    When the train split holds real sentences, the threshold is read on those only, because the made-up
    #    sentences are much easier and would give a threshold that is too low for real pages.
    per_class = min(int(y.sum()), int((1 - y).sum()))
    calibrated = per_class >= CALIBRATE_MIN_PER_CLASS and n_groups >= 3
    oof = np.zeros(len(y))
    for a, b in cv.split(X, y, groups):
        if len(set(y[a])) < 2:
            raise DatasetError("a cross-validation fold has only one class; add sources or labels")
        cal = groups[a] if calibrated and len(set(groups[a])) >= 3 else None
        s, c = _fit(X[a], y[a], w[a], best_C, seed, calibrate_groups=cal)
        oof[b] = _proba(s, c, X[b])
    oof = _rule_zeroed(oof, texts, ctxs)
    real = np.array([it.get("origin") == "real" for it in train_items])
    use_real = real.sum() >= 20 and len(set(y[real])) == 2
    pick = real if use_real else np.ones(len(y), dtype=bool)
    threshold, reached = pick_threshold(y[pick], oof[pick])
    val_metrics = _metrics(y[pick], (oof[pick] >= threshold).astype(int))
    val_how = ("out-of-fold scores on real train sentences, folds grouped by source" if use_real
               else "out-of-fold scores on all train sentences, folds grouped by source")

    # 3. refit on all of train
    scaler, clf = _fit(X, y, w, best_C, seed, calibrate_groups=groups if calibrated else None)
    FIT_IDS = [it["id"] for it in train_items]

    info = E.model_info()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": MODEL_NAME, "scaler": scaler, "classifier": clf, "feature_names": list(FEATURE_NAMES),
                 "embedding": info, "threshold": threshold, "seed": seed}, out / f"{MODEL_NAME}.joblib")

    counts = {}
    for it in items:
        key = f"{it.get('origin', 'unknown')}_{it['split']}"
        counts[key] = counts.get(key, 0) + 1
    card = {
        "model": MODEL_NAME,
        "dataset_id": dataset_id,
        "synthetic_only": synthetic_only,
        "include_decisions": include_decisions,
        "counts_per_origin": counts,
        "train_used": {"n": len(train_items), "good": int(y.sum()), "bad": int(len(y) - y.sum()), "sources": n_groups},
        "embedding": info,
        "features": list(FEATURE_NAMES),
        "classifier": {"type": "LogisticRegression", "class_weight": "balanced", "C": best_C, "calibrated": calibrated,
                       "cv": f"GroupKFold({min(5, n_groups)}) by source on train", "cv_average_precision": cv_scores},
        "threshold": threshold,
        "target_precision": TARGET_PRECISION,
        "target_precision_reached": reached,
        "validation": {"how": val_how, **val_metrics},
        "test_split_used_for": "predictions file only",
        "trained_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(),
        "seeds": {"train": seed, "validation_split": seed, "classifier": seed},
    }
    (out / f"{MODEL_NAME}.json").write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")

    if predictions_dir is not None and not synthetic_only:
        write_predictions(items, scaler, clf, threshold, Path(predictions_dir),
                          extra={"dataset_id": dataset_id, "trained_at": card["trained_at"]})
    return card


def write_predictions(items: list[dict], scaler, clf, threshold: float, folder: Path,
                      extra: Optional[dict] = None) -> Path:
    """Scores every dataset item (train and test) the way the live brain does: rules first, then the model."""
    from atlas.brain.rules import hard_reject
    texts = [it["text"] for it in items]
    ctxs = _contexts(items)
    scores = _proba(scaler, clf, build_matrix(texts, ctxs)) if texts else np.zeros(0)
    rows = []
    for it, t, c, sc in zip(items, texts, ctxs, scores):
        rule = hard_reject(t, c)
        if rule:
            rows.append({"id": it["id"], "score": 0.0, "keep": False, "reasons": rule})
        else:
            keep = bool(sc >= threshold)
            rows.append({"id": it["id"], "score": round(float(sc), 6), "keep": keep, "reasons": [] if keep else ["low_score"]})
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{MODEL_NAME}.json"
    body = {"model": MODEL_NAME, "threshold": threshold, **(extra or {}), "items": rows}   # extra: dataset_id, trained_at
    path.write_text(json.dumps(body, indent=1) + "\n",
                    encoding="utf-8")
    return path


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m atlas.brain.train", description="Train the fact scorer.")
    ap.add_argument("--dataset", type=Path, default=None, help="labelling/dataset.json by default")
    ap.add_argument("--synthetic-only", action="store_true", help="train on data/brain/synthetic.json only")
    ap.add_argument("--include-decisions", action="store_true", help="also use origin=decision items")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    from atlas.brain.embed import EmbeddingUnavailable
    try:
        card = train(args.dataset, args.synthetic_only, args.include_decisions, args.out)
    except (DatasetError, EmbeddingUnavailable) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    v = card["validation"]
    print(f"{MODEL_NAME}: C={card['classifier']['C']} threshold={card['threshold']:.4f} "
          f"validation precision={v['precision']} recall={v['recall']} (n={v['n']})")
    if not card["target_precision_reached"]:
        print(f"WARNING: precision {TARGET_PRECISION} was not reached on validation; threshold left at 0.5. "
              "See the model card.", file=sys.stderr)
    print(f"weights and card in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
