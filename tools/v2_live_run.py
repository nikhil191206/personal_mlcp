"""Live run of Version 2 on real startups (public pages only, the usual compliance gate and 3 s delay).

  python -m tools.v2_live_run "Storelectric=https://storelectric.com/" "HyET Hydrogen=https://hyethydrogen.com/" ...

Each job goes through the four checkpoints with approvals made by this script (it is a test driver, not a person).
Jobs are saved under the Volume prefix in .env (or --prefix). The table is written to docs/v2/live_run_results.md.
Page text is never saved; the script prints only counts."""
from __future__ import annotations

import argparse
import os
import time
from datetime import date

from atlas.v2.models import Decision


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("startups", nargs="+", help='"Name=https://website/" (the website is optional)')
    ap.add_argument("--prefix", help="Volume prefix (default: ATLAS_PATH_PREFIX from .env)")
    ap.add_argument("--out", default="docs/v2/live_run_results.md")
    args = ap.parse_args(argv)
    if args.prefix is not None:
        os.environ["ATLAS_PATH_PREFIX"] = args.prefix
    from atlas import storage
    from atlas.v2 import fields as F
    from atlas.v2.engine import Engine
    from atlas.v2.store import JobStore, VolumeBackend

    eng = Engine(JobStore(VolumeBackend()))
    rows = []
    for spec in args.startups:
        name, _, site = spec.partition("=")
        t0 = time.time()
        job = eng.create_job(name.strip(), site.strip() or None)
        trail = [job.status]
        for cp in ("CP1", "CP2", "CP3", "CP4"):
            if not job.status.startswith("AWAITING"):
                break
            job = eng.decide(job.job_id, Decision(checkpoint=cp, action="approve", by="live-run script"))
            trail.append(job.status)
        filled = {dp.field_id for dp in job.data_points if dp.value and dp.value != F.TO_COMPLETE}
        trl = job.assessment.trl if job.assessment else None
        conflicts = sum(1 for dp in job.data_points if dp.conflict)
        rows.append(dict(name=name.strip(), status=job.status, secs=round(time.time() - t0), docs=len(job.documents),
                         points=len(job.data_points), fields=len(filled), trl=trl, conflicts=conflicts,
                         notices=len(job.notices), id=job.job_id, trail=" > ".join(trail)))
        print(rows[-1], flush=True)
    prefix = storage.get_settings().atlas_path_prefix or "(none)"
    lines = ["# Version 2 live run on real startups", "",
             f"Run date: {date.today().isoformat()} · Volume prefix: `{prefix}` · public pages only, usual compliance gate, "
             "approvals made by the script. No page text is saved.", "",
             "| Startup | Final status | Pages read | Data points | Fields filled (of 41) | Conflicts | TRL | Notices | Time (s) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['name']} | {r['status']} | {r['docs']} | {r['points']} | {r['fields']} | {r['conflicts']} | "
                     f"{r['trl'] if r['trl'] else '-'} | {r['notices']} | {r['secs']} |")
    lines += ["", "Status trail per job:", ""] + [f"- {r['name']}: {r['trail']} (job {r['id']})" for r in rows]
    open(args.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("written", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
