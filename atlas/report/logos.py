"""Company logos for the reports.

Two places, in this order:
1. the logo copied from the company's own website when its profile was read (companies/<run>/index.json, stored_path);
2. the ONE logo folder of the project, Final_UI/src/logos/<company-id>.png (or .jpg, .jpeg, .gif). The website shows the
   same files, so a logo added there appears on the site and in every report.
Only images both report builders can draw are returned (PNG, JPEG, GIF; usable_logo drops the rest, SVG included).
A company without a logo gets none here; the Version 2 report then prints the company name as a wordmark
(atlas/v2/report.py). Nothing is invented and no website is contacted here.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

LOGO_DIR = Path(__file__).resolve().parents[2] / "Final_UI" / "src" / "logos"
EXTENSIONS = ("png", "jpg", "jpeg", "gif")


def _company_id(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "company"


def _usable(data: Optional[bytes]) -> Optional[bytes]:
    from atlas.report.company_report import usable_logo
    return usable_logo(data)


def file_logo(name: str) -> Optional[bytes]:
    """A logo file the team placed in the logo folder (Final_UI/src/logos/), or None."""
    cid = _company_id(name)
    for ext in EXTENSIONS:
        path = LOGO_DIR / f"{cid}.{ext}"
        if path.is_file():
            data = _usable(path.read_bytes())
            if data:
                return data
    return None


def logos_for(run_id: str, names: list[str]) -> dict[str, bytes]:
    """{company name: logo bytes} for the companies that have one. Never raises: a missing logo is just absent."""
    stored: dict[str, str] = {}
    try:
        from atlas import storage
        index = storage.read_json(f"companies/{run_id}/index.json")
        for p in index.get("companies", []):
            path = (p.get("logo") or {}).get("stored_path")
            if path:
                stored[p.get("company_id", "")] = path
    except Exception:
        stored = {}
    found: dict[str, bytes] = {}
    for name in names:
        data = None
        path = stored.get(_company_id(name))
        if path:
            try:
                from atlas import storage
                data = _usable(storage.read_bytes(path))
            except Exception:
                data = None
        data = data or file_logo(name)
        if data:
            found[name] = data
    return found
