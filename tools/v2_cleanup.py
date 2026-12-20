"""Delete Version 2 test jobs (and the source registry) from YOUR Databricks Volume prefix.

  python -m tools.v2_cleanup                 show what would be deleted (nothing is deleted)
  python -m tools.v2_cleanup --yes           delete it
  python -m tools.v2_cleanup --prefix dev/ragini --yes     use another prefix than the one in .env

Only files under <prefix>/v2/ are touched: v2/jobs/*.json and v2/registry.json. Never run it on a shared prefix
that holds jobs somebody still needs.
"""
from __future__ import annotations

import argparse
import os
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prefix", help="Volume prefix (default: ATLAS_PATH_PREFIX from .env)")
    ap.add_argument("--yes", action="store_true", help="really delete (without it only the list is shown)")
    ap.add_argument("--keep-registry", action="store_true", help="keep v2/registry.json (trusted / blocked sites)")
    args = ap.parse_args(argv)
    if args.prefix is not None:
        os.environ["ATLAS_PATH_PREFIX"] = args.prefix
    from atlas import storage
    from databricks.sdk.errors import NotFound

    prefix = storage.get_settings().atlas_path_prefix or "(none)"
    targets: list[str] = []
    try:
        targets += [f"v2/jobs/{n}" for n in storage.list_dir("v2/jobs") if n.endswith(".json")]
    except NotFound:
        pass
    if not args.keep_registry and storage.exists("v2/registry.json"):
        targets.append("v2/registry.json")
    print(f"Prefix: {prefix}")
    if not targets:
        print("Nothing to delete.")
        return 0
    for t in targets:
        print(("delete " if args.yes else "would delete ") + t)
    if not args.yes:
        print(f"{len(targets)} file(s). Run again with --yes to delete them.")
        return 0
    client = storage._client()
    for t in targets:
        client.files.delete(storage._full(t))
    print(f"Deleted {len(targets)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
