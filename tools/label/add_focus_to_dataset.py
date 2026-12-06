"""Adds the focused-pool labels to the TEST split of an existing dataset (train is left exactly as it was).

    python tools/label/add_focus_to_dataset.py --labels labelling/focus_labels_claude/labels_claude.json --labeller-note "claude, checked against team labels (91% agreement, kappa 0.74)"

Writes labelling/dataset.json (the old one is kept as labelling/dataset_v1.json) and labelling/pool_all.json (old pool + focus pool,
for the rules baseline).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def merge(dataset: dict, pool: dict, labels: dict, source_tag: str) -> dict:
    """New dataset: all old items unchanged, plus the focus items as real test items. Never touches train."""
    by_id = {i["id"]: i for i in pool["items"]}
    test_sources = {i["source_id"] for i in dataset["items"] if i["origin"] == "real" and i["split"] == "test"}
    train_sources = {i["source_id"] for i in dataset["items"] if i["origin"] == "real" and i["split"] == "train"}
    known = {" ".join(i["text"].lower().split()) for i in dataset["items"]}
    added = []
    for entry in labels["labels"]:
        item = by_id[entry["id"]]
        if item["source_id"] in train_sources or item["source_id"] not in test_sources:
            raise ValueError(f"{entry['id']} comes from a source that is not a test source: {item['source_id']}")
        if " ".join(item["text"].lower().split()) in known:
            raise ValueError(f"{entry['id']} is already in the dataset")
        added.append({"id": entry["id"], "text": item["text"], "label": entry["label"], "bad_reason": entry["bad_reason"],
                      "origin": "real", "split": "test", "weight": 3.0, "source_id": item["source_id"],
                      "company": item.get("company"), "agreement": source_tag})
    synthetic = []                                   # current data/brain/synthetic.json replaces the old copies (train only)
    for syn in json.loads((ROOT / "data" / "brain" / "synthetic.json").read_text(encoding="utf-8"))["items"]:
        synthetic.append({"id": syn["id"], "text": syn["text"], "label": syn["label"], "bad_reason": syn["bad_reason"],
                          "origin": "synthetic", "split": "train", "weight": 1.0, "source_id": "synthetic:" + syn["style"],
                          "company": None, "agreement": "single"})
    items = [i for i in dataset["items"] if i["origin"] != "synthetic"] + synthetic + added
    out = {k: v for k, v in dataset.items() if k not in ("items", "counts", "dataset_id", "built_at")}
    digest = hashlib.sha1(json.dumps([[i["id"], i["label"], i["split"]] for i in items]).encode()).hexdigest()[:8]
    out["dataset_id"] = f"{dataset['dataset_id']}+{pool['pool_id']}_{digest}"
    out["built_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out["counts"] = {"train": sum(i["split"] == "train" for i in items), "test": sum(i["split"] == "test" for i in items),
                     "real": sum(i["origin"] == "real" for i in items), "synthetic": sum(i["origin"] == "synthetic" for i in items)}
    out["items"] = items
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--agreement-tag", default="single", help="what to write in the agreement field")
    args = ap.parse_args(argv)
    from atlas import storage
    lab = ROOT / "labelling"
    old = json.loads((lab / "dataset.json").read_text(encoding="utf-8"))
    if "+" in old["dataset_id"]:
        raise SystemExit("dataset.json already has focus items; restore dataset_v1.json first")
    pool = storage.read_json("labelling/pool_focus.json")
    labels = json.loads(Path(args.labels).read_text(encoding="utf-8"))
    if labels["pool_id"] != pool["pool_id"]:
        raise SystemExit(f"labels are for {labels['pool_id']}, the pool is {pool['pool_id']}")
    new = merge(old, pool, labels, args.agreement_tag)
    (lab / "dataset_v1.json").write_text(json.dumps(old, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (lab / "dataset.json").write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    old_pool = storage.read_json("labelling/pool_real.json")
    allp = {"pool_id": pool["pool_id"], "created_at": pool["created_at"], "guide_version": 1, "items": old_pool["items"] + pool["items"]}
    (lab / "pool_all.json").write_text(json.dumps(allp, ensure_ascii=False) + "\n", encoding="utf-8")
    good = sum(i["label"] == "good" and i["split"] == "test" for i in new["items"])
    print(f"{new['dataset_id']}: {new['counts']}; good in test: {good}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
