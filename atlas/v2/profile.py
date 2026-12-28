"""The Version 2 scouting profile: checkpoint modes, limits and channels. The file config/v2/profile.yaml is owned by
Parth; the same defaults apply when the file is missing."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parent.parent.parent
MODES = ("on", "auto", "off")
CONF_ORDER = {"low": 0, "medium": 1, "high": 2}


class Profile(BaseModel):
    checkpoints: dict[str, str] = Field(default_factory=lambda: {"CP1": "on", "CP2": "on", "CP3": "on"})
    auto_confidence: str = "high"
    max_reruns: int = 3
    reminder_hours: float = 12
    search_calls_per_job: int = 2
    search_results_per_call: int = 5
    max_documents: int = 10
    max_pages_per_domain: int = 4     # one listed page plus up to three more from the same site
    channels: dict[str, bool] = Field(default_factory=lambda: {
        "stored_items": True, "sec_edgar": True, "news_mentions": True, "own_site": True, "search": False})
    reviewers: list[str] = Field(default_factory=list)

    @field_validator("checkpoints", mode="before")
    @classmethod
    def _yaml_booleans(cls, v):
        """YAML reads a bare on / off as true / false; accept both spellings."""
        if isinstance(v, dict):
            return {k: ("on" if m is True else "off" if m is False else m) for k, m in v.items()}
        return v

    @field_validator("checkpoints")
    @classmethod
    def _modes(cls, v: dict[str, str]) -> dict[str, str]:
        out = {"CP1": "on", "CP2": "on", "CP3": "on"}
        for k, mode in v.items():
            if k == "CP4":
                continue  # final approval is mandatory
            if k not in out:
                raise ValueError(f"unknown checkpoint {k}")
            if str(mode).lower() not in MODES:
                raise ValueError(f"{k}: mode must be one of {', '.join(MODES)}")
            out[k] = str(mode).lower()
        return out

    @field_validator("auto_confidence")
    @classmethod
    def _conf(cls, v: str) -> str:
        if v not in ("medium", "high"):
            raise ValueError("auto_confidence must be medium or high")
        return v

    def mode(self, checkpoint: str) -> str:
        return "on" if checkpoint == "CP4" else self.checkpoints.get(checkpoint, "on")


def load_profile(path: Optional[str] = None) -> Profile:
    p = Path(path) if path else ROOT / "config" / "v2" / "profile.yaml"
    if not p.is_file():
        return Profile()
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if "schema_version" in data:  # the file Parth wrote groups its keys; flatten them for the engine
        data = _flatten(data)
    return Profile.model_validate(data)


def _flatten(d: dict) -> dict:
    """Parth's grouped file -> the flat keys of Profile. Unknown keys are ignored."""
    out: dict = {}
    cps = d.get("checkpoints") or {}
    auto = d.get("auto_approve") or {}
    modes = {k: (v.get("mode", "on") if isinstance(v, dict) else v) for k, v in cps.items()}
    if not auto.get("enabled", False):  # auto-approve is switched off in the file: "auto" means "on"
        modes = {k: ("on" if str(m).lower() == "auto" else m) for k, m in modes.items()}
    out["checkpoints"] = modes
    if "confidence_threshold" in auto:
        out["auto_confidence"] = "high" if float(auto["confidence_threshold"]) >= 0.8 else "medium"
    rer = d.get("reruns") or {}
    if "max_reruns_per_checkpoint" in rer:
        out["max_reruns"] = rer["max_reruns_per_checkpoint"]
    rem = d.get("reminders") or {}
    if "initial_after_hours" in rem:
        out["reminder_hours"] = rem["initial_after_hours"]
    se = d.get("search") or {}
    if "max_search_calls_per_job" in se:
        out["search_calls_per_job"] = se["max_search_calls_per_job"]
    if "max_results_per_search_call" in se:
        out["search_results_per_call"] = se["max_results_per_search_call"]
    if "max_documents_per_job" in se:
        out["max_documents"] = se["max_documents_per_job"]
    if "max_pages_per_domain" in se:
        out["max_pages_per_domain"] = se["max_pages_per_domain"]
    names = {"company_website": "own_site", "sec_edgar": "sec_edgar", "gdelt": "news_mentions", "web_search": "search",
             "trade_rss_feeds": "stored_items"}
    chans = {"stored_items": True}
    for k, v in (d.get("channels") or {}).items():
        if k in names and isinstance(v, dict) and not v.get("prohibited"):
            chans[names[k]] = bool(v.get("enabled", False))
    out["channels"] = chans
    return out
