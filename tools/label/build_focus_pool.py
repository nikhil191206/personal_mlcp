"""Builds a second, focused labelling pool for the held-out TEST sources only.

The first pool was random, so almost nothing in it was about compressors (only 6 good sentences in the test split).
This one keeps only sentences from the sources that are held out of training (the test sources in labelling/dataset.json)
that mention compressor or industry terms, skips anything already labelled, and picks them in a fixed, outcome-blind way
(a keyword rule and a seed, never the model's score). Everything goes to one person.

    python tools/label/build_focus_pool.py --who nikhil --size 150 [--seed 7]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DOMAIN = re.compile(
    r"compress|air end|airend|screw|rotary|vacuum|pneumatic|blower|dryer|nitrogen|centrifugal|reciprocating|turbo|"
    r"energy efficien|leak|plant|factory|manufactur|acqui|launch|invest|expan|capacity|contract|supply|customer|"
    r"service|product|facility|partner|announce", re.I)
DOE_CAP = 0.12          # energy-policy sentences are kept as realistic noise but capped
NAMES = ["nikhil", "ragini", "sachi", "parth"]


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def pick(candidates: list[dict], used: set[str], test_sources: set[str], size: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    seen, pool = set(), []
    for c in sorted(candidates, key=lambda c: c["text"]):
        t = c["text"]
        k = norm(t)
        if (c["source_id"] not in test_sources or k in used or k in seen or t.endswith("…") or "<PERSON>" in t or "�" in t
                or not 40 <= len(t) <= 350 or not DOMAIN.search(t)):
            continue
        seen.add(k)
        pool.append(c)
    rng.shuffle(pool)
    doe = [c for c in pool if c["source_id"] == "doe_newsroom"][: round(size * DOE_CAP)]
    rest = [c for c in pool if c["source_id"] != "doe_newsroom"]
    # spread over the other sources so one site does not dominate
    by: dict[str, list[dict]] = {}
    for c in rest:
        by.setdefault(c["source_id"], []).append(c)
    out, want = list(doe), size
    while len(out) < want and any(by.values()):
        for s in sorted(by):
            if by[s] and len(out) < want:
                out.append(by[s].pop())
    rng.shuffle(out)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", default="nikhil", choices=NAMES)
    ap.add_argument("--size", type=int, default=150)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args(argv)
    import hashlib
    from datetime import datetime, timezone
    from atlas import storage
    from tools.label.make_pool_js import build as to_js

    ds = json.loads((ROOT / "labelling" / "dataset.json").read_text(encoding="utf-8"))
    real = [i for i in ds["items"] if i.get("origin") == "real"]
    test_sources = {i["source_id"] for i in real if i["split"] == "test"}
    train_sources = {i["source_id"] for i in real if i["split"] == "train"}
    assert not (test_sources & train_sources)
    used = {norm(i["text"]) for i in real}
    cand = storage.read_json("labelling/candidates.json")
    chosen = pick(cand["kept"] + cand["others"], used, test_sources, args.size, args.seed)
    items = [{"id": f"f_{n:04d}", **c, "rank_by_rules": None, "shared": False, "assigned_to": args.who}
             for n, c in enumerate(chosen, 1)]
    digest = hashlib.sha1("".join(i["text"] for i in items).encode()).hexdigest()[:8]
    pool = {"pool_id": f"focus_{digest}", "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "guide_version": 1, "items": items}
    (Path(__file__).with_name("pool.js")).write_text(to_js(pool), encoding="utf-8")
    storage.write_json("labelling/pool_focus.json", pool)
    counts = {}
    for i in items:
        counts[i["source_id"]] = counts.get(i["source_id"], 0) + 1
    print(f"pool {pool['pool_id']}: {len(items)} sentences for {args.who}; by source {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
