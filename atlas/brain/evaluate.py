"""Evaluator for the Stage 4 fact-scoring brain and rules baseline (Task P3).

Owner: Parth. Spec: parent4.md sections 4.4, 6.3, 8 and parth4.md Task P3.

Public API:
    evaluate(predictions, dataset, split="test") -> dict
    baseline_predictions(pool) -> dict
    score_with_model(dataset, *, weights_path=WEIGHTS, card_path=None, split="test", threshold=None) -> tuple[dict, dict]
    verdict_sentence(model_report, baseline_report) -> tuple[bool, str]
    python -m atlas.brain.evaluate --predictions FILE [--baseline POOL] --dataset FILE --write-doc docs/brain_results.md
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

import numpy as np

from atlas.brain import WEIGHTS as DEFAULT_WEIGHTS, configure, score_sentences
from atlas.brain.dataset import BAD_REASON_ORDER
from atlas.brain.embed import EmbeddingUnavailable, model_info
from atlas.brain.features import FEATURE_NAMES
from atlas.brain.rules import hard_reject
from atlas.brain.train import MODEL_NAME, build_matrix
from atlas.models import (
    DatasetFile,
    PoolFile,
    PredictionItem,
    PredictionsFile,
    utc_now_iso,
)

BOOTSTRAP_RESAMPLES = 1000
DEFAULT_SEED = 7
TARGET_PRECISION = 0.90
TARGET_RECALL = 0.70
RECALL_TOLERANCE = 0.05
LOW_POSITIVE_SUPPORT_THRESHOLD = 30
MAX_ERROR_EXAMPLES = 25

VERDICT_PASS = "the model beats the rules on precision with recall within 0.05, so it becomes the default"
VERDICT_FAIL = "the model does not, so the rules stay the default"

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_PATH = ROOT / "labelling" / "dataset.json"
DEFAULT_DOC_PATH = ROOT / "docs" / "brain_results.md"


class EvaluatorError(ValueError):
    """Raised when inputs, IDs, splits, or model artefacts fail evaluator validation."""


class _VolumeStore:
    """Lazy storage wrapper so offline evaluation and unit tests never touch Databricks."""

    def read_json(self, path: str) -> Any:
        from atlas import storage
        return storage.read_json(path)


def _load_json_or_pool(path_or_vol: str, store: Any) -> dict:
    local = Path(path_or_vol)
    if local.exists():
        raw = local.read_text(encoding="utf-8")
        if local.suffix == ".js" and "window.POOL = " in raw:
            return json.loads(raw.split("window.POOL = ", 1)[1].rstrip().rstrip(";"))
        return json.loads(raw)
    if store is not None:
        return store.read_json(path_or_vol)
    raise FileNotFoundError(f"file not found: {path_or_vol}")


def _ratio(num: float, den: float) -> Optional[float]:
    return round(float(num / den), 4) if den > 0 else None


def _f1_from_pr(precision: Optional[float], recall: Optional[float]) -> Optional[float]:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return round(float(2.0 * precision * recall / (precision + recall)), 4)


def _confusion_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    weights: Optional[np.ndarray] = None,
) -> dict[str, Any]:
    """Compute binary metrics treating good (1) as positive and keep=True (1) as predicted positive."""
    if weights is None:
        w = np.ones(len(y_true), dtype=np.float64)
    else:
        w = weights.astype(np.float64)

    tp = float(np.sum(w[(y_true == 1) & (y_pred == 1)]))
    fp = float(np.sum(w[(y_true == 0) & (y_pred == 1)]))
    tn = float(np.sum(w[(y_true == 0) & (y_pred == 0)]))
    fn = float(np.sum(w[(y_true == 1) & (y_pred == 0)]))
    total = tp + fp + tn + fn

    pos_p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    pos_r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    pos_f1 = (2.0 * pos_p * pos_r / (pos_p + pos_r)) if (pos_p + pos_r) > 0 else 0.0
    acc = (tp + tn) / total if total > 0 else 0.0

    neg_p = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    neg_r = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    neg_f1 = (2.0 * neg_p * neg_r / (neg_p + neg_r)) if (neg_p + neg_r) > 0 else 0.0

    return {
        "tp": int(round(tp)) if weights is None else round(tp, 4),
        "fp": int(round(fp)) if weights is None else round(fp, 4),
        "tn": int(round(tn)) if weights is None else round(tn, 4),
        "fn": int(round(fn)) if weights is None else round(fn, 4),
        "precision": round(pos_p, 4),
        "recall": round(pos_r, 4),
        "f1": round(pos_f1, 4),
        "accuracy": round(acc, 4),
        "precision_defined": bool((tp + fp) > 0),
        "recall_defined": bool((tp + fn) > 0),
        "per_class": {
            "good": {
                "precision": round(pos_p, 4),
                "recall": round(pos_r, 4),
                "f1": round(pos_f1, 4),
                "support": int(np.sum(y_true == 1)) if weights is None else round(tp + fn, 4),
            },
            "bad": {
                "precision": round(neg_p, 4),
                "recall": round(neg_r, 4),
                "f1": round(neg_f1, 4),
                "support": int(np.sum(y_true == 0)) if weights is None else round(tn + fp, 4),
            },
        },
        "macro_f1": round(0.5 * (pos_f1 + neg_f1), 4),
    }


def _bootstrap_interval(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    seed: int = DEFAULT_SEED,
    n_resamples: int = BOOTSTRAP_RESAMPLES,
) -> dict[str, Any]:
    """Deterministic 95% percentile bootstrap intervals for precision and recall."""
    n = len(y_true)
    if n == 0 or n_resamples <= 0:
        return {
            "seed": seed,
            "resamples": n_resamples,
            "precision_ci_95": [0.0, 0.0],
            "recall_ci_95": [0.0, 0.0],
            "valid_precision_resamples": 0,
            "valid_recall_resamples": 0,
        }

    rng = np.random.default_rng(seed)
    precisions: list[float] = []
    recalls: list[float] = []
    for _ in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = y_pred[idx]
        tp = int(np.sum((yt == 1) & (yp == 1)))
        fp = int(np.sum((yt == 0) & (yp == 1)))
        fn = int(np.sum((yt == 1) & (yp == 0)))
        if tp + fp > 0:
            precisions.append(tp / (tp + fp))
        if tp + fn > 0:
            recalls.append(tp / (tp + fn))

    def _ci(vals: list[float]) -> list[float]:
        if not vals:
            return [0.0, 0.0]
        lo, hi = np.percentile(vals, [2.5, 97.5])
        return [round(float(lo), 4), round(float(hi), 4)]

    return {
        "seed": seed,
        "resamples": n_resamples,
        "precision_ci_95": _ci(precisions),
        "recall_ci_95": _ci(recalls),
        "valid_precision_resamples": len(precisions),
        "valid_recall_resamples": len(recalls),
    }


def _validate_predictions_and_dataset(
    predictions: dict,
    dataset: dict,
    split: str,
) -> tuple[PredictionsFile, DatasetFile, list[dict[str, Any]]]:
    if split not in ("train", "test", "all"):
        raise EvaluatorError(f"split must be one of ('train', 'test', 'all'), got {split!r}")
    if not isinstance(dataset, dict):
        raise EvaluatorError("dataset must be a JSON object")
    if not isinstance(predictions, dict):
        raise EvaluatorError("predictions must be a JSON object")

    try:
        ds = DatasetFile.model_validate(dataset)
    except Exception as exc:
        raise EvaluatorError(f"invalid dataset: {exc}") from exc

    try:
        pred = PredictionsFile.model_validate(predictions)
    except Exception as exc:
        raise EvaluatorError(f"invalid predictions: {exc}") from exc

    if not pred.items:
        raise EvaluatorError("predictions contain no items")

    ds_ids: list[str] = [it.id for it in ds.items]
    if len(ds_ids) != len(set(ds_ids)):
        raise EvaluatorError("dataset contains duplicate item IDs")
    ds_id_set = set(ds_ids)

    pred_by_id: dict[str, PredictionItem] = {}
    dup_preds: list[str] = []
    for item in pred.items:
        if item.id in pred_by_id:
            dup_preds.append(item.id)
        pred_by_id[item.id] = item
    if dup_preds:
        raise EvaluatorError(f"predictions contain duplicate item IDs: {', '.join(sorted(set(dup_preds)))}")

    unknown_pred_ids = sorted(set(pred_by_id) - ds_id_set)
    if unknown_pred_ids:
        raise EvaluatorError(
            f"prediction IDs missing from dataset ({len(unknown_pred_ids)}): {', '.join(unknown_pred_ids)}"
        )

    split_items = ds.items if split == "all" else [it for it in ds.items if it.split == split]
    if not split_items:
        raise EvaluatorError(f"dataset split {split!r} has no items")

    if split == "test":
        non_real = [it.id for it in split_items if it.origin != "real"]
        if non_real:
            raise EvaluatorError(
                f"test split must contain real items only; found non-real IDs: {', '.join(non_real)}"
            )

    missing_pred_ids = sorted(it.id for it in split_items if it.id not in pred_by_id)
    if missing_pred_ids:
        raise EvaluatorError(
            f"dataset {split!r} items missing from predictions ({len(missing_pred_ids)}): {', '.join(missing_pred_ids)}"
        )

    rows = [{"item": it, "pred": pred_by_id[it.id]} for it in split_items]
    return pred, ds, rows


def baseline_predictions(pool: dict) -> dict:
    """Build a rules_baseline predictions payload from a validated PoolFile (keep = kept_by_rules)."""
    if not isinstance(pool, dict):
        raise EvaluatorError("pool must be a JSON object")
    try:
        parsed = PoolFile.model_validate(pool)
    except Exception as exc:
        raise EvaluatorError(f"invalid pool: {exc}") from exc

    rows = []
    seen: set[str] = set()
    for item in parsed.items:
        if item.id in seen:
            raise EvaluatorError(f"duplicate item id in pool: {item.id}")
        seen.add(item.id)
        keep = bool(item.kept_by_rules)
        rows.append({
            "id": item.id,
            "score": 1.0 if keep else 0.0,
            "keep": keep,
            "reasons": [],
        })
    return PredictionsFile(model="rules_baseline", threshold=0.5, items=rows).model_dump()


def score_with_model(
    dataset: dict,
    *,
    weights_path: Path = DEFAULT_WEIGHTS,
    card_path: Optional[Path] = None,
    split: str = "test",
    threshold: Optional[float] = None,
) -> tuple[dict, dict]:
    """Load the saved fact-scorer weights and score the target dataset split deterministically."""
    if split not in ("train", "test", "all"):
        raise EvaluatorError(f"split must be one of ('train', 'test', 'all'), got {split!r}")
    if not isinstance(dataset, dict):
        raise EvaluatorError("dataset must be a JSON object")
    try:
        ds = DatasetFile.model_validate(dataset)
    except Exception as exc:
        raise EvaluatorError(f"invalid dataset: {exc}") from exc

    w_path = Path(weights_path)
    if not w_path.exists():
        raise EvaluatorError(
            f"trained model weights not found at {w_path}. "
            "Sachi must train the model first with 'python -m atlas.brain.train'."
        )

    import joblib

    try:
        bundle = joblib.load(w_path)
    except Exception as exc:
        raise EvaluatorError(f"cannot read model weights {w_path}: {exc}") from exc

    want_emb = (bundle.get("embedding") or {}).get("name")
    have_emb = model_info()["name"]
    if want_emb != have_emb:
        raise EvaluatorError(
            f"weights {w_path} were trained on embedding {want_emb!r}, but current embedder is {have_emb!r}"
        )
    if bundle.get("feature_names") != list(FEATURE_NAMES):
        raise EvaluatorError(f"weights {w_path} feature_names do not match current atlas.brain.features.FEATURE_NAMES")

    used_threshold = float(threshold if threshold is not None else bundle.get("threshold", 0.5))
    model_name = str(bundle.get("model", MODEL_NAME))

    c_path = Path(card_path) if card_path is not None else w_path.with_suffix(".json")
    card: dict[str, Any] = {}
    if c_path.exists():
        try:
            card = json.loads(c_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise EvaluatorError(f"cannot read model card {c_path}: {exc}") from exc

    target_items = ds.items if split == "all" else [it for it in ds.items if it.split == split]
    if not target_items:
        raise EvaluatorError(f"dataset split {split!r} has no items")
    if split == "test" and any(it.origin != "real" for it in target_items):
        raise EvaluatorError("test split contains non-real items; refusing to evaluate")

    # Use atlas.brain public API when loading the canonical default weights path; otherwise evaluate bundle directly.
    use_public_brain = False
    try:
        use_public_brain = w_path.resolve() == DEFAULT_WEIGHTS.resolve()
    except OSError:
        use_public_brain = False

    rows: list[dict[str, Any]] = []
    if use_public_brain:
        try:
            configure(mode="brain", threshold=used_threshold)
            scored = score_sentences([it.text for it in target_items], context=None)
        except Exception as exc:
            raise EvaluatorError(f"cannot score with atlas.brain: {exc}") from exc
        # Re-apply company context for items that carry item.company so behaviour matches train.write_predictions.
        if any(it.company for it in target_items):
            company_idx = [i for i, it in enumerate(target_items) if it.company]
            for i in company_idx:
                it = target_items[i]
                scored[i] = score_sentences([it.text], context={"company": it.company, "title": None})[0]
        for it, sc in zip(target_items, scored):
            rows.append({"id": it.id, "score": round(float(sc.score), 6), "keep": bool(sc.keep), "reasons": list(sc.reasons)})
    else:
        scaler, clf = bundle["scaler"], bundle["classifier"]
        texts = [it.text for it in target_items]
        ctxs = [{"company": it.company, "title": None} for it in target_items]
        try:
            X = build_matrix(texts, ctxs)
            probs = np.clip(clf.predict_proba(scaler.transform(X))[:, 1], 0.0, 1.0)
        except EmbeddingUnavailable as exc:
            raise EvaluatorError(f"embedding model unavailable: {exc}") from exc
        for it, t, c, prob in zip(target_items, texts, ctxs, probs):
            rule = hard_reject(t, c)
            if rule:
                rows.append({"id": it.id, "score": 0.0, "keep": False, "reasons": rule})
            else:
                keep = bool(prob >= used_threshold)
                rows.append({
                    "id": it.id,
                    "score": round(float(prob), 6),
                    "keep": keep,
                    "reasons": [] if keep else ["low_score"],
                })

    predictions = PredictionsFile(model=model_name, threshold=used_threshold, items=rows).model_dump()
    meta = {
        "weights_path": str(w_path),
        "card_path": str(c_path) if c_path.exists() else None,
        "card": card,
        "trained_dataset_id": card.get("dataset_id"),
        "synthetic_only": card.get("synthetic_only"),
        "trained_at": card.get("trained_at"),
        "git_commit": card.get("git_commit"),
    }
    return predictions, meta


def evaluate(
    predictions: dict,
    dataset: dict,
    split: str = "test",
    *,
    seed: int = DEFAULT_SEED,
    bootstrap_resamples: int = BOOTSTRAP_RESAMPLES,
) -> dict:
    """Evaluate predictions against ground-truth dataset labels on the requested split."""
    pred_file, ds, rows = _validate_predictions_and_dataset(predictions, dataset, split)

    y_true = np.array([1 if r["item"].label == "good" else 0 for r in rows], dtype=np.int64)
    y_pred = np.array([1 if r["pred"].keep else 0 for r in rows], dtype=np.int64)
    weights = np.array([float(r["item"].weight) for r in rows], dtype=np.float64)

    overall = _confusion_metrics(y_true, y_pred)
    weighted = _confusion_metrics(y_true, y_pred, weights=weights)
    ci = _bootstrap_interval(y_true, y_pred, seed=seed, n_resamples=bootstrap_resamples)

    good_support = int(np.sum(y_true == 1))
    bad_support = int(np.sum(y_true == 0))
    unique_weights = sorted({round(float(w), 6) for w in weights})
    weights_uniform = len(unique_weights) == 1

    # Per bad_reason rejection recall (out of ground-truth bad items)
    bad_reason_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "rejected": 0, "kept_fp": 0})
    for r in rows:
        it, p = r["item"], r["pred"]
        if it.label == "bad":
            code = it.bad_reason or "unspecified"
            bad_reason_buckets[code]["total"] += 1
            if not p.keep:
                bad_reason_buckets[code]["rejected"] += 1
            else:
                bad_reason_buckets[code]["kept_fp"] += 1

    per_bad_reason: dict[str, dict[str, Any]] = {}
    ordered_codes = list(BAD_REASON_ORDER) + sorted(k for k in bad_reason_buckets if k not in BAD_REASON_ORDER)
    for code in ordered_codes:
        if code in bad_reason_buckets:
            b = bad_reason_buckets[code]
            per_bad_reason[code] = {
                "total": b["total"],
                "rejected": b["rejected"],
                "kept_fp": b["kept_fp"],
                "rejection_recall": _ratio(b["rejected"], b["total"]),
            }

    # Per source_id breakdown
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_source[r["item"].source_id or "unknown"].append(r)

    per_source: dict[str, dict[str, Any]] = {}
    for src in sorted(by_source):
        src_rows = by_source[src]
        sy = np.array([1 if r["item"].label == "good" else 0 for r in src_rows], dtype=np.int64)
        sp = np.array([1 if r["pred"].keep else 0 for r in src_rows], dtype=np.int64)
        tp = int(np.sum((sy == 1) & (sp == 1)))
        fp = int(np.sum((sy == 0) & (sp == 1)))
        tn = int(np.sum((sy == 0) & (sp == 0)))
        fn = int(np.sum((sy == 1) & (sp == 0)))
        p_val = _ratio(tp, tp + fp)
        r_val = _ratio(tp, tp + fn)
        per_source[src] = {
            "total": len(src_rows),
            "good": int(np.sum(sy == 1)),
            "bad": int(np.sum(sy == 0)),
            "predicted_keep": int(np.sum(sp == 1)),
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "precision": p_val,
            "recall": r_val,
            "f1": _f1_from_pr(p_val, r_val),
            "accuracy": _ratio(tp + tn, len(src_rows)),
        }

    # Privacy-safe error records (no raw pool text written to reports)
    false_positives: list[dict[str, Any]] = []
    false_negatives: list[dict[str, Any]] = []
    for r in rows:
        it, p = r["item"], r["pred"]
        rec = {
            "id": it.id,
            "source_id": it.source_id or "unknown",
            "actual": it.label,
            "bad_reason": it.bad_reason,
            "predicted_keep": bool(p.keep),
            "score": round(float(p.score), 6),
            "reasons": list(p.reasons),
        }
        if it.label == "bad" and p.keep:
            false_positives.append(rec)
        elif it.label == "good" and not p.keep:
            false_negatives.append(rec)
    false_positives.sort(key=lambda x: (-x["score"], x["id"]))
    false_negatives.sort(key=lambda x: (x["score"], x["id"]))

    warnings: list[str] = []
    if good_support < LOW_POSITIVE_SUPPORT_THRESHOLD:
        warnings.append(
            f"Low positive support on {split!r} split: only {good_support} good example(s) vs "
            f"{bad_support} bad example(s); good-class precision/recall/F1 and bootstrap intervals have high variance."
        )
    if not overall["precision_defined"]:
        warnings.append(f"No items were predicted as keep on {split!r}; positive precision is 0.0 (0 predicted keeps).")

    meets_precision = bool(overall["precision_defined"] and overall["precision"] >= TARGET_PRECISION)
    meets_recall = bool(overall["recall_defined"] and overall["recall"] >= TARGET_RECALL)

    origin_counts: dict[str, int] = defaultdict(int)
    for r in rows:
        origin_counts[r["item"].origin] += 1

    return {
        "model": pred_file.model,
        "dataset_id": ds.dataset_id,
        "split": split,
        "evaluated_at": utc_now_iso(),
        "threshold": pred_file.threshold,
        "n": len(rows),
        "good_support": good_support,
        "bad_support": bad_support,
        "predicted_keep": int(np.sum(y_pred == 1)),
        "predicted_reject": int(np.sum(y_pred == 0)),
        "origins": dict(sorted(origin_counts.items())),
        "sources": list(per_source.keys()),
        "confusion": {
            "tp": overall["tp"],
            "fp": overall["fp"],
            "tn": overall["tn"],
            "fn": overall["fn"],
        },
        "precision": overall["precision"],
        "recall": overall["recall"],
        "f1": overall["f1"],
        "accuracy": overall["accuracy"],
        "macro_f1": overall["macro_f1"],
        "per_class": overall["per_class"],
        "weighted": {
            "weights_uniform": weights_uniform,
            "unique_weights": unique_weights,
            "precision": weighted["precision"],
            "recall": weighted["recall"],
            "f1": weighted["f1"],
            "accuracy": weighted["accuracy"],
        },
        "bootstrap": ci,
        "targets": {
            "target_precision": TARGET_PRECISION,
            "target_recall": TARGET_RECALL,
            "meets_precision": meets_precision,
            "meets_recall": meets_recall,
            "meets_both": meets_precision and meets_recall,
        },
        "per_bad_reason": per_bad_reason,
        "per_source": per_source,
        "errors": {
            "false_positive_count": len(false_positives),
            "false_negative_count": len(false_negatives),
            "false_positives": false_positives[:MAX_ERROR_EXAMPLES],
            "false_negatives": false_negatives[:MAX_ERROR_EXAMPLES],
        },
        "warnings": warnings,
    }


def verdict_sentence(model_report: dict, baseline_report: dict) -> tuple[bool, str]:
    """Compare model against rules baseline using exact Stage 4 rule (precision beat & recall within 0.05)."""
    mp = float(model_report["precision"])
    mr = float(model_report["recall"])
    bp = float(baseline_report["precision"])
    br = float(baseline_report["recall"])
    beats = (mp > bp) and (mr >= br - RECALL_TOLERANCE - 1e-12)
    return beats, VERDICT_PASS if beats else VERDICT_FAIL


def _fmt_num(val: Optional[float]) -> str:
    return f"{val:.4f}" if val is not None else "n/a"


def _fmt_ci(ci: list[float]) -> str:
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def render_results_markdown(
    dataset_id: str,
    *,
    baseline_report: Optional[dict] = None,
    model_report: Optional[dict] = None,
    model_meta: Optional[dict] = None,
    model_pending_reason: Optional[str] = None,
) -> str:
    """Render docs/brain_results.md comparing baseline and trained model transparently."""
    ref = model_report or baseline_report
    if ref is None:
        raise EvaluatorError("cannot render results document without either baseline or model evaluation report")

    lines: list[str] = [
        "# Fact Brain Evaluation Results",
        "",
        f"- **Dataset ID:** `{dataset_id}`",
        f"- **Split evaluated:** `{ref['split']}` (`n={ref['n']}`: `{ref['good_support']}` good, `{ref['bad_support']}` bad; origins: `{ref['origins']}`)",
        f"- **Evaluated at:** `{ref['evaluated_at']}`",
    ]
    if model_meta:
        card = model_meta.get("card") or {}
        lines.append(
            f"- **Model artefact:** `{model_meta.get('weights_path')}` "
            f"(card dataset=`{card.get('dataset_id')}`, `synthetic_only={card.get('synthetic_only')}`, "
            f"trained_at=`{card.get('trained_at')}`, git_commit=`{card.get('git_commit')}`)"
        )
    elif model_pending_reason:
        lines.append(f"- **Model status:** **PENDING** — {model_pending_reason}")

    if ref["warnings"]:
        lines.extend(["", "## Class Support & Dataset Warnings"])
        for w in ref["warnings"]:
            lines.append(f"- **Warning:** {w}")
        lines.append("- Held-out test sources were kept whole (`0` train/test source overlap); classes were not artificially rebalanced.")

    lines.extend([
        "",
        "## Side-by-Side Comparison (`test` split)",
        "",
        "| Metric | Rules Baseline (`rules_baseline`) | Fact Model |",
        "|---|---|---|",
    ])

    def _row(label: str, base_val: str, mod_val: str) -> None:
        lines.append(f"| {label} | {base_val} | {mod_val} |")

    b = baseline_report
    m = model_report
    _row("Threshold", _fmt_num(b["threshold"]) if b else "n/a", _fmt_num(m["threshold"]) if m else "PENDING")
    _row("Predicted Keep / Reject", f"{b['predicted_keep']} / {b['predicted_reject']}" if b else "n/a", f"{m['predicted_keep']} / {m['predicted_reject']}" if m else "PENDING")
    _row("Confusion (TP / FP / TN / FN)", f"{b['confusion']['tp']} / {b['confusion']['fp']} / {b['confusion']['tn']} / {b['confusion']['fn']}" if b else "n/a", f"{m['confusion']['tp']} / {m['confusion']['fp']} / {m['confusion']['tn']} / {m['confusion']['fn']}" if m else "PENDING")
    _row("Precision (`good` class)", _fmt_num(b["precision"]) if b else "n/a", _fmt_num(m["precision"]) if m else "PENDING")
    _row("Precision 95% Bootstrap CI (1,000, seed=7)", _fmt_ci(b["bootstrap"]["precision_ci_95"]) if b else "n/a", _fmt_ci(m["bootstrap"]["precision_ci_95"]) if m else "PENDING")
    _row("Recall (`good` class)", _fmt_num(b["recall"]) if b else "n/a", _fmt_num(m["recall"]) if m else "PENDING")
    _row("Recall 95% Bootstrap CI (1,000, seed=7)", _fmt_ci(b["bootstrap"]["recall_ci_95"]) if b else "n/a", _fmt_ci(m["bootstrap"]["recall_ci_95"]) if m else "PENDING")
    _row("F1 (`good` class)", _fmt_num(b["f1"]) if b else "n/a", _fmt_num(m["f1"]) if m else "PENDING")
    _row("Accuracy", _fmt_num(b["accuracy"]) if b else "n/a", _fmt_num(m["accuracy"]) if m else "PENDING")
    _row("Bad-Class Specificity (`bad` recall)", _fmt_num(b["per_class"]["bad"]["recall"]) if b else "n/a", _fmt_num(m["per_class"]["bad"]["recall"]) if m else "PENDING")
    _row("Macro F1", _fmt_num(b["macro_f1"]) if b else "n/a", _fmt_num(m["macro_f1"]) if m else "PENDING")
    _row("Decision D10 Targets (P >= 0.90, R >= 0.70)", ("MET" if b["targets"]["meets_both"] else "NOT MET") if b else "n/a", ("MET" if m["targets"]["meets_both"] else "NOT MET") if m else "PENDING")

    lines.extend(["", "## Verdict"])
    if b and m:
        _, sentence = verdict_sentence(m, b)
        lines.append(f"**Result:** {sentence}.")
    else:
        lines.append("**Result:** Pending Sachi's real-data training run (`python -m atlas.brain.train`); `rules` remains the default.")

    # Bad reason rejection table
    lines.extend([
        "",
        "## Rejection Recall by `bad_reason`",
        "",
        "| `bad_reason` | Support | Baseline Rejected | Baseline Recall | Model Rejected | Model Recall |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    reasons_source = (m or b)["per_bad_reason"]
    for code, stats in reasons_source.items():
        br_row = b["per_bad_reason"].get(code) if b else None
        mr_row = m["per_bad_reason"].get(code) if m else None
        lines.append(
            f"| `{code}` | {stats['total']} | "
            f"{br_row['rejected'] if br_row else 'n/a'} | {_fmt_num(br_row['rejection_recall']) if br_row else 'n/a'} | "
            f"{mr_row['rejected'] if mr_row else 'PENDING'} | {_fmt_num(mr_row['rejection_recall']) if mr_row else 'PENDING'} |"
        )

    # Per-source table
    lines.extend([
        "",
        "## Per-Source Breakdown",
        "",
        "| `source_id` | Total | Good | Bad | Baseline P / R | Model P / R |",
        "|---|---:|---:|---:|---|---|",
    ])
    sources_map = (m or b)["per_source"]
    for src, stats in sources_map.items():
        bs = b["per_source"].get(src) if b else None
        ms = m["per_source"].get(src) if m else None
        b_pr = f"{_fmt_num(bs['precision'])} / {_fmt_num(bs['recall'])}" if bs else "n/a"
        m_pr = f"{_fmt_num(ms['precision'])} / {_fmt_num(ms['recall'])}" if ms else "PENDING"
        lines.append(f"| `{src}` | {stats['total']} | {stats['good']} | {stats['bad']} | {b_pr} | {m_pr} |")

    return "\n".join(lines) + "\n"


def _print_cli_summary(label: str, rep: dict) -> None:
    c = rep["confusion"]
    ci = rep["bootstrap"]
    print(f"[{label}] model={rep['model']} dataset={rep['dataset_id']} split={rep['split']} n={rep['n']} "
          f"(good={rep['good_support']}, bad={rep['bad_support']}) threshold={rep['threshold']:.4f}")
    print(f"  Confusion: TP={c['tp']} FP={c['fp']} TN={c['tn']} FN={c['fn']}")
    print(f"  Precision={rep['precision']:.4f} 95%CI={ci['precision_ci_95']} | "
          f"Recall={rep['recall']:.4f} 95%CI={ci['recall_ci_95']} | F1={rep['f1']:.4f} | Accuracy={rep['accuracy']:.4f}")
    for w in rep["warnings"]:
        print(f"  WARNING: {w}", file=sys.stderr)


def main(argv: Optional[list[str]] = None, *, store: Any = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m atlas.brain.evaluate", description="Evaluate Stage 4 fact-brain predictions.")
    ap.add_argument("--predictions", default=None, help="Predictions JSON file (e.g. labelling/predictions/fact_scorer_v1.json)")
    ap.add_argument("--weights", default=None, help="Trained weights .joblib file (used to score --split directly if --predictions is omitted)")
    ap.add_argument("--baseline", default=None, help="Pool JSON/.js file for rules_baseline comparison")
    ap.add_argument("--dataset", default=str(DEFAULT_DATASET_PATH), help="Dataset JSON file (default: labelling/dataset.json)")
    ap.add_argument("--split", default="test", choices=("test", "train", "all"), help="Dataset split to evaluate (default: test)")
    ap.add_argument("--threshold", type=float, default=None, help="Optional threshold override when scoring from --weights")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Bootstrap RNG seed (default: 7)")
    ap.add_argument("--write-doc", default=None, help="Optional markdown report output path (e.g. docs/brain_results.md)")
    ap.add_argument("--out-json", default=None, help="Optional JSON metrics report output path")
    args = ap.parse_args(argv)

    if not args.predictions and not args.weights and not args.baseline:
        print("ERROR: specify at least one of --predictions, --weights, or --baseline", file=sys.stderr)
        return 2

    active_store = store
    try:
        dataset = _load_json_or_pool(args.dataset, active_store)
        ds_id = dataset.get("dataset_id", "unknown")

        baseline_rep: Optional[dict] = None
        if args.baseline:
            pool = _load_json_or_pool(args.baseline, active_store)
            base_preds = baseline_predictions(pool)
            ds_ids = {it["id"] for it in dataset.get("items", [])}
            extra_pool_ids = sorted(p["id"] for p in base_preds["items"] if p["id"] not in ds_ids)
            if extra_pool_ids:
                base_preds["items"] = [p for p in base_preds["items"] if p["id"] in ds_ids]
            baseline_rep = evaluate(base_preds, dataset, split=args.split, seed=args.seed)
            if extra_pool_ids:
                baseline_rep["excluded_pool_ids"] = extra_pool_ids
            _print_cli_summary("rules_baseline", baseline_rep)

        model_rep: Optional[dict] = None
        model_meta: Optional[dict] = None
        if args.predictions:
            preds = _load_json_or_pool(args.predictions, active_store)
            model_rep = evaluate(preds, dataset, split=args.split, seed=args.seed)
            _print_cli_summary(model_rep["model"], model_rep)
        elif args.weights:
            preds, model_meta = score_with_model(
                dataset,
                weights_path=Path(args.weights),
                split=args.split,
                threshold=args.threshold,
            )
            model_rep = evaluate(preds, dataset, split=args.split, seed=args.seed)
            _print_cli_summary(model_rep["model"], model_rep)

        if baseline_rep and model_rep:
            _, sentence = verdict_sentence(model_rep, baseline_rep)
            print(f"Verdict: {sentence}")

        if args.out_json:
            out_payload = {
                "dataset_id": ds_id,
                "split": args.split,
                "baseline": baseline_rep,
                "model": model_rep,
                "model_meta": model_meta,
                "verdict": verdict_sentence(model_rep, baseline_rep)[1] if (baseline_rep and model_rep) else None,
            }
            out_json_path = Path(args.out_json)
            out_json_path.parent.mkdir(parents=True, exist_ok=True)
            out_json_path.write_text(json.dumps(out_payload, indent=2) + "\n", encoding="utf-8")

        if args.write_doc:
            pending_msg = (
                "No real-data predictions or weights supplied; awaiting Sachi's retraining run on labelling/dataset.json."
                if model_rep is None
                else None
            )
            md = render_results_markdown(
                ds_id,
                baseline_report=baseline_rep,
                model_report=model_rep,
                model_meta=model_meta,
                model_pending_reason=pending_msg,
            )
            doc_path = Path(args.write_doc)
            doc_path.parent.mkdir(parents=True, exist_ok=True)
            doc_path.write_text(md, encoding="utf-8")
            print(f"Wrote markdown report to {doc_path}")
    except (FileNotFoundError, json.JSONDecodeError, EvaluatorError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
