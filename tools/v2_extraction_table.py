"""Markdown table of extraction results over the page fixtures (docs/v2/extraction_results.md).

    python -m tools.v2_extraction_table

For each startup in tests/fixtures/pages/startups.json: data points, fields filled (of the 41 template fields),
values that are in expected.json (checked by hand) and wrong values (found by the rules but not in expected.json).
The real personal-data check is used, as in the engine."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from atlas.v2 import extract as X  # noqa: E402
from atlas.v2 import fields as F  # noqa: E402
from tests.fixtures.v2_pages import load_expected, load_startups  # noqa: E402

TARGET_FIELDS = 15


def rows():
    expected = load_expected()
    for s in load_startups():
        points = X.extract_points(s["company"], s["documents"], s["website"])
        truth = expected.get(s["company"], {})
        filled = sorted({p["field_id"] for p in points})
        wrong = [(p["field_id"], p["value"]) for p in points if p["value"] not in truth.get(p["field_id"], [])]
        yield s["company"], len(s["documents"]), len(points), filled, wrong


def main() -> int:
    data = list(rows())
    print("| Startup | Pages | Data points | Fields filled (of %d) | Wrong values found by hand |" % len(F.FIELDS))
    print("|---|---|---|---|---|")
    for company, pages, points, filled, wrong in data:
        shown = "none" if not wrong else "; ".join(f"{f}: {v}" for f, v in wrong)
        print(f"| {company} | {pages} | {points} | {len(filled)} | {shown} |")
    reached = sum(1 for _, _, _, filled, _ in data if len(filled) >= TARGET_FIELDS)
    print(f"\n{reached} of {len(data)} startups have {TARGET_FIELDS} or more fields filled "
          f"(target: at least 3).")
    print("\nFields filled per startup:")
    for company, _, _, filled, _ in data:
        print(f"- {company}: {', '.join(filled)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
