"""Human-labelled + synthetic dataset builder and agreement reporter for the fact brain (Stage 4, P2 + P4).

Owner: Parth. Spec: parent4.md sections 4.3, 6.3, 8, 9, 10 and parth4.md Tasks P2, P4.

Public API:
    agreement_report(pool, label_files) -> dict
    build_dataset(pool, label_files, synthetic, decisions=None, seed=7) -> dict
    python -m atlas.brain.dataset --pool P --labels L1 L2 ... --synthetic data/brain/synthetic.json --out labelling/dataset.json [--include-decisions]

Rules enforced here:
- Test items are ALWAYS origin="real". Synthetic (weight 1.0) and decision (weight 2.0) items are train-only.
- Real items (weight 3.0) are split by WHOLE source_id (never splitting a source across train and test),
  holding out at least 2 whole sources in test while targeting a 50/50 split stratified by `group`.
- Duplicate/invalid label records or insufficient sources raise explicit errors rather than being silently dropped.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Optional

from atlas.models import (
    BadReason,
    DatasetFile,
    LabelsFile,
    PoolFile,
    SyntheticFile,
    utc_now_iso,
)

REAL_WEIGHT = 3.0
DECISION_WEIGHT = 2.0
SYNTHETIC_WEIGHT = 1.0

DISAGREEMENT_THRESHOLD = 0.20
MIN_HOLDOUT_SOURCES = 2
TEST_SHARE_TARGET = 0.50

# Precedence order from docs/labelling_guide.md: "If two fit, pick the one higher in this list."
BAD_REASON_ORDER: tuple[str, ...] = (
    "page_text",
    "question",
    "cut_off",
    "how_to_advice",
    "advertising",
    "vague_reference",
    "off_topic",
    "no_detail",
)
VALID_BAD_REASONS = set(BAD_REASON_ORDER)
VALID_LABELS = {"good", "bad", "unsure"}
RUN_FILE = re.compile(r"^poc_([0-9]{8}T[0-9]{6}Z)\.json$")
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS_DIR = ROOT / "labelling" / "labels"
DEFAULT_SYNTHETIC_PATH = ROOT / "data" / "brain" / "synthetic.json"


class DatasetBuildError(ValueError):
    """Raised when pool, labels, synthetic data, or source split constraints cannot be satisfied."""


class _VolumeStore:
    """Lazy wrapper around atlas.storage so pure functions and unit tests run completely offline."""

    def read_json(self, path: str) -> Any:
        from atlas import storage
        return storage.read_json(path)

    def read_json_or_none(self, path: str) -> Any:
        from atlas import storage
        return storage.read_json_or_none(path)

    def write_json(self, path: str, obj: Any) -> None:
        from atlas import storage
        storage.write_json(path, obj)

    def list_dir(self, path: str = "") -> list[str]:
        from atlas import storage
        return storage.list_dir(path)


# ---------- validation & loading helpers ----------

def _norm_text(text: str) -> str:
    return " ".join((text or "").lower().split())


def _validate_pool(pool: dict) -> tuple[PoolFile, dict[str, dict]]:
    if not isinstance(pool, dict):
        raise DatasetBuildError("pool must be a JSON object")
    try:
        parsed = PoolFile.model_validate(pool)
    except Exception as exc:
        raise DatasetBuildError(f"invalid pool file: {exc}") from exc
    by_id: dict[str, dict] = {}
    for raw_item in pool.get("items", []):
        iid = raw_item["id"]
        if iid in by_id:
            raise DatasetBuildError(f"duplicate sentence id in pool: {iid!r}")
        by_id[iid] = raw_item
    return parsed, by_id


def _validate_label_files(
    pool_model: PoolFile,
    pool_by_id: dict[str, dict],
    label_files: list[dict],
) -> tuple[list[str], dict[str, dict[str, dict]]]:
    """Validate all label files against LabelsFile schema and pool ownership.

    Returns (sorted_labellers, votes_by_item_id) where votes_by_item_id[item_id][labeller] = entry dict.
    """
    if not label_files:
        raise DatasetBuildError("at least one label file is required")

    labellers_seen: set[str] = set()
    votes_by_item: dict[str, dict[str, dict]] = defaultdict(dict)

    for idx, lf in enumerate(label_files):
        if not isinstance(lf, dict):
            raise DatasetBuildError(f"label file #{idx + 1} must be a JSON object")
        try:
            parsed = LabelsFile.model_validate(lf)
        except Exception as exc:
            raise DatasetBuildError(f"invalid label file #{idx + 1}: {exc}") from exc

        who = parsed.labeller
        if who in labellers_seen:
            raise DatasetBuildError(f"duplicate label file for labeller {who!r}")
        labellers_seen.add(who)

        if parsed.pool_id != pool_model.pool_id:
            raise DatasetBuildError(
                f"label file for {who!r} has pool_id {parsed.pool_id!r}, expected {pool_model.pool_id!r}"
            )

        seen_ids: set[str] = set()
        for pos, entry in enumerate(parsed.labels, 1):
            if entry.id in seen_ids:
                raise DatasetBuildError(f"{who} label #{pos}: duplicate annotation for {entry.id!r}")
            seen_ids.add(entry.id)

            pool_item = pool_by_id.get(entry.id)
            if pool_item is None:
                raise DatasetBuildError(f"{who} label #{pos}: sentence id {entry.id!r} does not exist in pool")
            if pool_item["assigned_to"] not in (who, "all"):
                raise DatasetBuildError(
                    f"{who} label #{pos}: {entry.id!r} is assigned to {pool_item['assigned_to']!r}, not {who!r}"
                )

            if entry.label not in VALID_LABELS:
                raise DatasetBuildError(f"{who} label #{pos} ({entry.id}): invalid label {entry.label!r}")
            if entry.label == "bad" and entry.bad_reason not in VALID_BAD_REASONS:
                raise DatasetBuildError(
                    f"{who} label #{pos} ({entry.id}): label='bad' requires one of {sorted(VALID_BAD_REASONS)}, "
                    f"got {entry.bad_reason!r}"
                )
            if entry.label != "bad" and entry.bad_reason is not None:
                raise DatasetBuildError(
                    f"{who} label #{pos} ({entry.id}): bad_reason must be null when label={entry.label!r}"
                )

            votes_by_item[entry.id][who] = {
                "label": entry.label,
                "bad_reason": entry.bad_reason,
                "labelled_at": entry.labelled_at,
            }

    return sorted(labellers_seen), votes_by_item


def _pick_bad_reason(bad_votes: list[dict]) -> str:
    counts = Counter(v["bad_reason"] for v in bad_votes if v.get("bad_reason"))
    order_index = {code: i for i, code in enumerate(BAD_REASON_ORDER)}
    return min(counts, key=lambda code: (-counts[code], order_index.get(code, 999), code))


# ---------- agreement report ----------

def _cohens_kappa(labels_a: list[str], labels_b: list[str]) -> tuple[Optional[float], Optional[str]]:
    """Binary Cohen's kappa over ('good', 'bad'). Returns (None, note) when degenerate (p_e == 1.0)."""
    n = len(labels_a)
    if n == 0:
        return None, "insufficient overlapping annotations"
    agree = sum(1 for a, b in zip(labels_a, labels_b) if a == b)
    p_o = agree / n
    p_a_good = sum(1 for a in labels_a if a == "good") / n
    p_b_good = sum(1 for b in labels_b if b == "good") / n
    p_e = (p_a_good * p_b_good) + ((1.0 - p_a_good) * (1.0 - p_b_good))
    if abs(1.0 - p_e) < 1e-12:
        return None, "single class across both annotators; kappa undefined"
    return round((p_o - p_e) / (1.0 - p_e), 4), None


def agreement_report(pool: dict, label_files: list[dict]) -> dict:
    """Compute pairwise percent agreement, Cohen's kappa, and disagreement details on shared items."""
    pool_model, pool_by_id = _validate_pool(pool)
    labellers, votes_by_item = _validate_label_files(pool_model, pool_by_id, label_files)

    shared_items = [it for it in pool.get("items", []) if it.get("assigned_to") == "all"]
    comparable_shared = 0
    disagreements: list[dict] = []
    uncomparable_shared: list[dict] = []

    for it in shared_items:
        iid = it["id"]
        votes = votes_by_item.get(iid, {})
        non_unsure = {who: v for who, v in votes.items() if v["label"] in ("good", "bad")}
        if len(non_unsure) < 2:
            uncomparable_shared.append({
                "id": iid,
                "text": it["text"],
                "labels": {who: votes[who]["label"] for who in sorted(votes)},
                "reason": "fewer_than_two_non_unsure",
            })
            continue
        comparable_shared += 1
        distinct = {v["label"] for v in non_unsure.values()}
        if len(distinct) > 1:
            disagreements.append({
                "id": iid,
                "text": it["text"],
                "labels": {
                    who: {"label": votes[who]["label"], "bad_reason": votes[who]["bad_reason"]}
                    for who in sorted(votes)
                },
            })

    pairs: list[dict] = []
    for a, b in itertools.combinations(labellers, 2):
        la: list[str] = []
        lb: list[str] = []
        unsure_skipped = 0
        missing_pair = 0
        for it in shared_items:
            votes = votes_by_item.get(it["id"], {})
            va, vb = votes.get(a), votes.get(b)
            if va is None or vb is None:
                missing_pair += 1
                continue
            if va["label"] == "unsure" or vb["label"] == "unsure":
                unsure_skipped += 1
                continue
            la.append(va["label"])
            lb.append(vb["label"])

        n = len(la)
        if n == 0:
            pairs.append({
                "pair": [a, b],
                "compared": 0,
                "agreed": 0,
                "disagreed": 0,
                "agreement": None,
                "percent_agreement": None,
                "disagreement_rate": None,
                "cohens_kappa": None,
                "unsure_skipped": unsure_skipped,
                "missing": missing_pair,
                "note": "insufficient overlapping annotations",
            })
            continue

        agreed = sum(1 for x, y in zip(la, lb) if x == y)
        disagreed = n - agreed
        rate = agreed / n
        kappa, note = _cohens_kappa(la, lb)
        pairs.append({
            "pair": [a, b],
            "compared": n,
            "agreed": agreed,
            "disagreed": disagreed,
            "agreement": round(rate, 4),
            "percent_agreement": round(rate * 100.0, 2),
            "disagreement_rate": round(1.0 - rate, 4),
            "cohens_kappa": kappa,
            "unsure_skipped": unsure_skipped,
            "missing": missing_pair,
            "note": note,
        })

    per_labeller: dict[str, dict] = {}
    for who in labellers:
        all_votes = [v[who] for v in votes_by_item.values() if who in v]
        per_labeller[who] = {
            "total": len(all_votes),
            "good": sum(1 for v in all_votes if v["label"] == "good"),
            "bad": sum(1 for v in all_votes if v["label"] == "bad"),
            "unsure": sum(1 for v in all_votes if v["label"] == "unsure"),
        }

    overall_disagreement = (
        round(len(disagreements) / comparable_shared, 4) if comparable_shared > 0 else None
    )
    pair_disagreements = [p["disagreement_rate"] for p in pairs if p["disagreement_rate"] is not None]
    max_pair_disagreement = max(pair_disagreements) if pair_disagreements else None

    exceeds_threshold = bool(
        (overall_disagreement is not None and overall_disagreement > DISAGREEMENT_THRESHOLD)
        or (max_pair_disagreement is not None and max_pair_disagreement > DISAGREEMENT_THRESHOLD)
    )

    return {
        "pool_id": pool_model.pool_id,
        "labellers": labellers,
        "shared_total": len(shared_items),
        "comparable_shared": comparable_shared,
        "disagreed_count": len(disagreements),
        "disagreement_rate": overall_disagreement,
        "max_pair_disagreement_rate": max_pair_disagreement,
        "threshold": DISAGREEMENT_THRESHOLD,
        "needs_relabel": exceeds_threshold,
        "pairs": pairs,
        "per_labeller": per_labeller,
        "disagreements": disagreements,
        "uncomparable_shared": uncomparable_shared,
    }


# ---------- whole-source stratified splitting ----------

def _choose_holdout_sources(
    real_records: list[dict],
    seed: int = 7,
    min_holdout_sources: int = MIN_HOLDOUT_SOURCES,
) -> set[str]:
    """Select whole source_ids for the test split (>= min_holdout_sources), targeting 50/50 stratified by group.

    Rules:
    - Never split sentences of the same source_id across train and test (zero source leakage).
    - Fail clearly if any real item lacks source_id or if fewer than (min_holdout_sources + 1) sources exist.
    """
    if not real_records:
        raise DatasetBuildError("no usable real labelled items remain after resolution")

    missing_src = [r["id"] for r in real_records if not r.get("source_id")]
    if missing_src:
        raise DatasetBuildError(
            f"cannot perform whole-source split: {len(missing_src)} real item(s) lack source_id "
            f"(e.g. {missing_src[:3]})"
        )

    by_source: dict[str, list[dict]] = defaultdict(list)
    for r in real_records:
        by_source[r["source_id"]].append(r)

    sources = sorted(by_source)
    if len(sources) < min_holdout_sources + 1:
        raise DatasetBuildError(
            f"need at least {min_holdout_sources + 1} distinct source_id values to hold out "
            f"{min_holdout_sources} whole sources in test and keep real items in train; found {len(sources)}: {sources}"
        )

    groups = sorted({r["group"] for r in real_records})
    total_n = len(real_records)
    total_per_group = Counter(r["group"] for r in real_records)
    src_group_counts = {s: Counter(r["group"] for r in by_source[s]) for s in sources}
    src_totals = {s: len(by_source[s]) for s in sources}

    # Deterministic tie-breaker using seed
    rng = random.Random(seed)
    order_tie = {s: rng.random() for s in sources}

    def score_subset(test_srcs: tuple[str, ...]) -> tuple:
        test_n = sum(src_totals[s] for s in test_srcs)
        overall_err = abs((test_n / total_n) - TEST_SHARE_TARGET)
        group_err = 0.0
        for g in groups:
            g_tot = total_per_group[g]
            if g_tot:
                g_test = sum(src_group_counts[s][g] for s in test_srcs)
                group_err += abs((g_test / g_tot) - TEST_SHARE_TARGET)
        group_err /= max(len(groups), 1)
        # Ensure both train and test contain at least one example of each group when feasible
        missing_group_penalty = 0
        for g in groups:
            if total_per_group[g] >= 2:
                g_test = sum(src_group_counts[s][g] for s in test_srcs)
                if g_test == 0 or g_test == total_per_group[g]:
                    missing_group_penalty += 1
        tie = tuple(order_tie[s] for s in test_srcs)
        # Prefer balanced group + overall share, both train and test populated per group
        return (missing_group_penalty, round(overall_err + group_err, 6), round(overall_err, 6), -len(test_srcs), tie)

    best_subset: Optional[tuple[str, ...]] = None
    best_score: Optional[tuple] = None

    if len(sources) <= 18:
        max_k = len(sources) - 1
        for k in range(min_holdout_sources, max_k + 1):
            for comb in itertools.combinations(sources, k):
                sc = score_subset(comb)
                if best_score is None or sc < best_score:
                    best_score, best_subset = sc, comb
    else:
        # Deterministic greedy + seeded multi-start for larger source counts
        candidates = list(sources)
        rng.shuffle(candidates)
        chosen = list(candidates[:min_holdout_sources])
        remaining = candidates[min_holdout_sources:]
        for s in remaining:
            if len(chosen) >= len(sources) - 1:
                break
            if score_subset(tuple(sorted([*chosen, s]))) < score_subset(tuple(sorted(chosen))):
                chosen.append(s)
        best_subset = tuple(sorted(chosen))

    assert best_subset is not None
    return set(best_subset)


# ---------- decision ingestion helper ----------

def decisions_from_output(fact_decisions: dict[str, str], envelope: dict) -> list[dict]:
    """Convert settings/fact_decisions.json + an OutputEnvelope dict into decision records (weight 2.0, train only)."""
    if not fact_decisions:
        return []
    items_by_id = {it["id"]: it for it in (envelope or {}).get("items", []) if isinstance(it, dict) and "id" in it}
    out: list[dict] = []
    for item_id in sorted(fact_decisions):
        verdict = fact_decisions[item_id]
        if verdict not in ("approved", "denied"):
            continue
        item = items_by_id.get(item_id)
        if item is None:
            continue
        facts = [f.strip() for f in (item.get("key_facts") or []) if isinstance(f, str) and f.strip()]
        if not facts:
            continue
        label = "good" if verdict == "approved" else "bad"
        for idx, fact_text in enumerate(facts):
            rec_id = f"dec_{item_id}" if len(facts) == 1 else f"dec_{item_id}_{idx + 1}"
            out.append({
                "id": rec_id,
                "text": fact_text,
                "label": label,
                "bad_reason": None,
                "origin": "decision",
                "split": "train",
                "weight": DECISION_WEIGHT,
                "source_id": item.get("source_id"),
                "company": item.get("company"),
                "agreement": "single",
            })
    return out


def _normalise_decisions(decisions: Any) -> list[dict]:
    """Accept either a list of decision DatasetItems, {'items': [...]}, or {item_id: {'decision'/'label', 'text', ...}}."""
    if decisions is None:
        return []
    raw_list: list[dict] = []
    if isinstance(decisions, dict):
        if "items" in decisions and isinstance(decisions["items"], list):
            raw_list = decisions["items"]
        else:
            for item_id, payload in sorted(decisions.items()):
                if not isinstance(payload, dict):
                    raise DatasetBuildError(
                        f"decision {item_id!r} must include item text (or pass envelope via decisions_from_output)"
                    )
                verdict = payload.get("label") or ("good" if payload.get("decision") == "approved" else "bad" if payload.get("decision") == "denied" else None)
                if verdict not in ("good", "bad"):
                    raise DatasetBuildError(f"invalid decision verdict for {item_id!r}: {payload!r}")
                text = (payload.get("text") or "").strip()
                if not text:
                    raise DatasetBuildError(f"decision {item_id!r} has empty text")
                raw_list.append({
                    "id": payload.get("id") or f"dec_{item_id}",
                    "text": text,
                    "label": verdict,
                    "bad_reason": None,
                    "source_id": payload.get("source_id"),
                    "company": payload.get("company"),
                })
    elif isinstance(decisions, list):
        raw_list = decisions
    else:
        raise DatasetBuildError("decisions must be a dict, list, or None")

    out: list[dict] = []
    for entry in raw_list:
        label = entry.get("label")
        if label not in ("good", "bad"):
            raise DatasetBuildError(f"decision item {entry.get('id')!r} has invalid label {label!r}")
        text = (entry.get("text") or "").strip()
        if not text:
            raise DatasetBuildError(f"decision item {entry.get('id')!r} has empty text")
        out.append({
            "id": str(entry["id"]),
            "text": text,
            "label": label,
            "bad_reason": None,
            "origin": "decision",
            "split": "train",
            "weight": DECISION_WEIGHT,
            "source_id": entry.get("source_id"),
            "company": entry.get("company"),
            "agreement": "single",
        })
    return out


# ---------- core dataset builder ----------

def build_dataset_with_report(
    pool: dict,
    label_files: list[dict],
    synthetic: dict,
    decisions: Any = None,
    seed: int = 7,
    min_holdout_sources: int = MIN_HOLDOUT_SOURCES,
) -> tuple[dict, dict]:
    """Build the validated DatasetFile dict plus a rich summary/audit report (not written inside DatasetFile)."""
    pool_model, pool_by_id = _validate_pool(pool)
    labellers, votes_by_item = _validate_label_files(pool_model, pool_by_id, label_files)
    agreement = agreement_report(pool, label_files)

    try:
        synthetic_model = SyntheticFile.model_validate(synthetic)
    except Exception as exc:
        raise DatasetBuildError(f"invalid synthetic file: {exc}") from exc

    resolved_real: list[dict] = []
    excluded: dict[str, list[dict]] = {"tie": [], "insufficient_non_unsure": [], "unsure": [], "unlabelled": []}

    for it in pool.get("items", []):
        iid = it["id"]
        votes = votes_by_item.get(iid, {})
        assigned = it["assigned_to"]

        if assigned == "all":
            non_unsure = [v for v in votes.values() if v["label"] in ("good", "bad")]
            if len(non_unsure) < 2:
                excluded["insufficient_non_unsure"].append({"id": iid, "votes": votes})
                continue
            good_votes = [v for v in non_unsure if v["label"] == "good"]
            bad_votes = [v for v in non_unsure if v["label"] == "bad"]
            if len(good_votes) == len(bad_votes):
                excluded["tie"].append({"id": iid, "votes": votes})
                continue
            winner = "good" if len(good_votes) > len(bad_votes) else "bad"
            bad_reason: Optional[BadReason] = _pick_bad_reason(bad_votes) if winner == "bad" else None  # type: ignore[assignment]
            agr = "unanimous" if (len(good_votes) == 0 or len(bad_votes) == 0) else "majority"
            resolved_real.append({
                "id": iid,
                "text": it["text"],
                "label": winner,
                "bad_reason": bad_reason,
                "origin": "real",
                "weight": REAL_WEIGHT,
                "source_id": it.get("source_id"),
                "company": it.get("company"),
                "agreement": agr,
                "group": it["group"],
            })
        else:
            vote = votes.get(assigned)
            if vote is None:
                excluded["unlabelled"].append({"id": iid, "assigned_to": assigned})
                continue
            if vote["label"] == "unsure":
                excluded["unsure"].append({"id": iid, "labeller": assigned})
                continue
            resolved_real.append({
                "id": iid,
                "text": it["text"],
                "label": vote["label"],
                "bad_reason": vote["bad_reason"],
                "origin": "real",
                "weight": REAL_WEIGHT,
                "source_id": it.get("source_id"),
                "company": it.get("company"),
                "agreement": "single",
                "group": it["group"],
            })

    test_sources = _choose_holdout_sources(resolved_real, seed=seed, min_holdout_sources=min_holdout_sources)
    train_sources = sorted({r["source_id"] for r in resolved_real if r["source_id"] not in test_sources})

    dataset_items: list[dict] = []
    real_texts: set[str] = set()
    seen_ids: set[str] = set()

    for r in resolved_real:
        split = "test" if r["source_id"] in test_sources else "train"
        real_texts.add(_norm_text(r["text"]))
        seen_ids.add(r["id"])
        dataset_items.append({
            "id": r["id"],
            "text": r["text"],
            "label": r["label"],
            "bad_reason": r["bad_reason"],
            "origin": "real",
            "split": split,
            "weight": REAL_WEIGHT,
            "source_id": r["source_id"],
            "company": r["company"],
            "agreement": r["agreement"],
        })

    decision_items = _normalise_decisions(decisions)
    decisions_added = 0
    decisions_skipped_dupe = 0
    for d in decision_items:
        if _norm_text(d["text"]) in real_texts or d["id"] in seen_ids:
            decisions_skipped_dupe += 1
            continue
        seen_ids.add(d["id"])
        decisions_added += 1
        dataset_items.append(d)

    for syn in synthetic_model.items:
        if syn.id in seen_ids:
            raise DatasetBuildError(f"synthetic item id collides with existing item: {syn.id!r}")
        seen_ids.add(syn.id)
        group_tag = syn.style if syn.label == "good" else (syn.bad_reason or syn.style or "general")
        dataset_items.append({
            "id": syn.id,
            "text": syn.text,
            "label": syn.label,
            "bad_reason": syn.bad_reason,
            "origin": "synthetic",
            "split": "train",
            "weight": SYNTHETIC_WEIGHT,
            "source_id": f"synthetic:{group_tag}",
            "company": None,
            "agreement": "single",
        })

    # Stable deterministic dataset_id based on content (excluding timestamp)
    sig_payload = json.dumps(
        [(it["id"], it["label"], it["origin"], it["split"], it["weight"]) for it in dataset_items],
        separators=(",", ":"),
    )
    ds_hash = hashlib.sha1(sig_payload.encode("utf-8")).hexdigest()[:8]

    train_count = sum(1 for it in dataset_items if it["split"] == "train")
    test_count = sum(1 for it in dataset_items if it["split"] == "test")
    real_count = sum(1 for it in dataset_items if it["origin"] == "real")
    synthetic_count = sum(1 for it in dataset_items if it["origin"] == "synthetic")

    raw_dataset = {
        "dataset_id": f"ds_{pool_model.pool_id.removeprefix('pool_')}_{ds_hash}",
        "built_at": utc_now_iso(),
        "guide_version": pool_model.guide_version,
        "counts": {
            "train": train_count,
            "test": test_count,
            "real": real_count,
            "synthetic": synthetic_count,
        },
        "items": dataset_items,
    }
    validated = DatasetFile.model_validate(raw_dataset).model_dump(mode="json")

    summary = {
        "dataset_id": validated["dataset_id"],
        "label_files": len(label_files),
        "labellers": labellers,
        "valid_annotations": sum(len(lf.get("labels", [])) for lf in label_files),
        "unique_real_resolved": len(resolved_real),
        "excluded_counts": {k: len(v) for k, v in excluded.items()},
        "excluded": excluded,
        "decisions_added": decisions_added,
        "decisions_skipped_duplicate": decisions_skipped_dupe,
        "train_size": train_count,
        "test_size": test_count,
        "real_train": sum(1 for it in dataset_items if it["origin"] == "real" and it["split"] == "train"),
        "real_test": test_count,
        "test_sources": sorted(test_sources),
        "train_sources": train_sources,
        "weights": {"real": REAL_WEIGHT, "decision": DECISION_WEIGHT, "synthetic": SYNTHETIC_WEIGHT},
        "agreement": agreement,
    }
    return validated, summary


def build_dataset(
    pool: dict,
    label_files: list[dict],
    synthetic: dict,
    decisions: Any = None,
    seed: int = 7,
) -> dict:
    """Merge pool, human labels, synthetic examples, and optional decisions into a validated DatasetFile dict."""
    dataset, _ = build_dataset_with_report(pool, label_files, synthetic, decisions=decisions, seed=seed)
    return dataset


# ---------- CLI I/O helpers ----------

def _load_pool(path_or_vol: str, store: Any) -> dict:
    local = Path(path_or_vol)
    if local.exists():
        raw = local.read_text(encoding="utf-8")
        if local.suffix == ".js" and "window.POOL = " in raw:
            return json.loads(raw.split("window.POOL = ", 1)[1].rstrip().rstrip(";"))
        return json.loads(raw)
    return store.read_json(path_or_vol)


def _discover_label_paths(explicit: Optional[list[str]], labels_dir: Path = DEFAULT_LABELS_DIR) -> list[Path]:
    if explicit:
        paths = [Path(p) for p in explicit]
    else:
        if not labels_dir.is_dir():
            raise FileNotFoundError(f"labels directory not found: {labels_dir}")
        paths = sorted(labels_dir.glob("labels_*.json"))
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        raise FileNotFoundError(f"label file(s) not found: {', '.join(missing)}")
    if not paths:
        raise FileNotFoundError(f"no labels_*.json files found in {labels_dir}")
    return paths


def _latest_output(store: Any) -> Optional[dict]:
    names = store.list_dir("output")
    run_ids = sorted((m.group(1) for n in names if (m := RUN_FILE.match(n.rstrip("/")))), reverse=True)
    if not run_ids:
        return None
    return store.read_json(f"output/poc_{run_ids[0]}.json")


def _print_summary(summary: dict, out_location: str) -> None:
    agr = summary["agreement"]
    print(f"Dataset {summary['dataset_id']} ({agr['pool_id']})")
    print(f"  Label files: {summary['label_files']} ({', '.join(agr['labellers'])})")
    print(f"  Valid annotations read: {summary['valid_annotations']}")
    print(f"  Unique real resolved: {summary['unique_real_resolved']}")
    ex = summary["excluded_counts"]
    print(f"  Excluded: tie={ex['tie']}, insufficient={ex['insufficient_non_unsure']}, unsure={ex['unsure']}, unlabelled={ex['unlabelled']}")
    pct = f"{agr['disagreement_rate'] * 100:.1f}%" if agr["disagreement_rate"] is not None else "n/a"
    print(f"  Shared items: {agr['comparable_shared']}/{agr['shared_total']} comparable, {agr['disagreed_count']} disagreed ({pct})")
    for p in agr["pairs"]:
        pa = f"{p['percent_agreement']:.1f}%" if p["percent_agreement"] is not None else "n/a"
        kp = f"{p['cohens_kappa']:.4f}" if p["cohens_kappa"] is not None else "n/a"
        note = f" ({p['note']})" if p["note"] else ""
        print(f"    {p['pair'][0]} vs {p['pair'][1]}: n={p['compared']}, agreement={pa}, kappa={kp}{note}")
    print(f"  Split: train={summary['train_size']} (real={summary['real_train']}, decisions={summary['decisions_added']}), test={summary['test_size']} (real only)")
    print(f"  Test holdout sources ({len(summary['test_sources'])}): {', '.join(summary['test_sources'])}")
    print(f"  Train real sources ({len(summary['train_sources'])}): {', '.join(summary['train_sources'])}")
    print(f"  Sample weights: real={REAL_WEIGHT}, decision={DECISION_WEIGHT}, synthetic={SYNTHETIC_WEIGHT}")
    print(f"  Written to: {out_location}")


def main(argv: Optional[list[str]] = None, *, store: Any = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m atlas.brain.dataset", description="Build the Stage 4 fact-brain dataset.")
    ap.add_argument("--pool", default="labelling/pool_real.json", help="Pool JSON path in Volume (or local .json/.js)")
    ap.add_argument("--labels", nargs="+", default=None, help="Paths to labels_<name>.json files (default: labelling/labels/labels_*.json)")
    ap.add_argument("--synthetic", default=str(DEFAULT_SYNTHETIC_PATH), help="Path to synthetic.json")
    ap.add_argument("--out", default="labelling/dataset.json", help="Output path in Databricks Volume (or local path with --local-out)")
    ap.add_argument("--include-decisions", action="store_true", help="Include approved/denied Facts clicks from settings/fact_decisions.json")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--local-out", action="store_true", help="Write --out to the local path instead of Databricks Volume (Decision D1 temporary use only)")
    args = ap.parse_args(argv)

    active_store = store or _VolumeStore()
    try:
        label_paths = _discover_label_paths(args.labels)
        label_files = [json.loads(p.read_text(encoding="utf-8")) for p in label_paths]
        syn_path = Path(args.synthetic)
        if not syn_path.exists():
            raise FileNotFoundError(f"synthetic file not found: {syn_path}")
        synthetic = json.loads(syn_path.read_text(encoding="utf-8"))
        pool = _load_pool(args.pool, active_store)

        decisions_data = None
        if args.include_decisions:
            fact_decisions = active_store.read_json_or_none("settings/fact_decisions.json") or {}
            envelope = _latest_output(active_store) or {}
            decisions_data = decisions_from_output(fact_decisions, envelope)

        dataset, summary = build_dataset_with_report(pool, label_files, synthetic, decisions=decisions_data, seed=args.seed)
    except (FileNotFoundError, json.JSONDecodeError, DatasetBuildError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    agr = summary["agreement"]
    if agr["needs_relabel"]:
        _print_summary(summary, "(not written: disagreement exceeds 20%)")
        print("fix the guide and relabel these", file=sys.stderr)
        for item in agr["disagreements"]:
            print(f"  - {item['id']}: {item['text'][:100]} -> {item['labels']}", file=sys.stderr)
        return 2

    if args.local_out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        dest = str(out_path)
    else:
        active_store.write_json(args.out, dataset)
        dest = f"Volume:{args.out}"

    _print_summary(summary, dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
