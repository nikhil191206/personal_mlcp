"""Version 2 data contracts. Owner: Nikhil. Everyone imports from here; do not redefine these classes.

The names follow section 4.2 of the parent file. Two extra optional fields on Job help the engine:
`step` (the phase the job is in or failed in) and `feedback` (the last rejection text).
Page text is never saved: Document.text is excluded from every dump.
"""
from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from atlas.models import utc_now_iso

JobStatus = Literal["QUEUED", "RUNNING", "AWAITING_CP1", "AWAITING_CP2", "AWAITING_CP3", "AWAITING_APPROVAL",
                    "DONE", "FAILED"]
CheckpointName = Literal["CP1", "CP2", "CP3", "CP4"]
ActionName = Literal["approve", "edit", "reject"]
ConfidenceLevel = Literal["high", "medium", "low"]
DomainStatus = Literal["trusted", "new", "blocked"]
CitationState = Literal["pending", "confirmed", "rejected"]
PhaseName = Literal["plan", "research", "assess", "report"]

STATUSES = ("QUEUED", "RUNNING", "AWAITING_CP1", "AWAITING_CP2", "AWAITING_CP3", "AWAITING_APPROVAL", "DONE", "FAILED")
WAITING = ("AWAITING_CP1", "AWAITING_CP2", "AWAITING_CP3", "AWAITING_APPROVAL")
QUOTE_MAX = 200
JOB_ID = re.compile(r"^job_[0-9A-Za-z]+_[0-9a-f]{4,}$")


def new_job_id() -> str:
    return f"job_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{secrets.token_hex(2)}"


class ResearchPlan(BaseModel):
    field_ids: list[str] = Field(default_factory=list)
    queries: list[str] = Field(default_factory=list)
    channels: list[str] = Field(default_factory=list)


class Document(BaseModel):
    doc_id: str
    url: str
    title: str = ""
    channel: str
    published_at: Optional[str] = None
    retrieved_at: str = Field(default_factory=utc_now_iso)
    text: str = Field(default="", exclude=True)  # kept in memory only, never saved


class DataPoint(BaseModel):
    field_id: str
    value: str
    source_url: str
    quote: str = ""
    source_date: Optional[str] = None
    confidence: ConfidenceLevel = "low"
    domain_status: DomainStatus = "new"
    conflict: bool = False
    citation: CitationState = "pending"

    @field_validator("quote", mode="before")
    @classmethod
    def _short_quote(cls, v: Any) -> Any:
        return v[:QUOTE_MAX] if isinstance(v, str) else v


class Assessment(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    trl: Optional[int] = Field(default=None, ge=1, le=9)
    trl_reason: str = ""
    is_draft: bool = True


class VersionRow(BaseModel):
    version: str
    changes: str = ""
    name_role: str = ""
    date: str = ""


class Report(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)
    logo_path: Optional[str] = None
    product_image_path: Optional[str] = None
    versions: list[VersionRow] = Field(default_factory=list)


class Decision(BaseModel):
    checkpoint: CheckpointName
    action: ActionName
    feedback: Optional[str] = None
    edits: Optional[dict[str, Any]] = None
    by: str = "reviewer"
    at: str = Field(default_factory=utc_now_iso)


class Job(BaseModel):
    job_id: str = Field(default_factory=new_job_id)
    company: str
    website: Optional[str] = None
    focus: Optional[str] = None
    status: JobStatus = "QUEUED"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    plan: Optional[ResearchPlan] = None
    documents: list[Document] = Field(default_factory=list)
    data_points: list[DataPoint] = Field(default_factory=list)
    assessment: Optional[Assessment] = None
    report: Optional[Report] = None
    decisions: list[Decision] = Field(default_factory=list)
    iterations: dict[str, int] = Field(default_factory=dict)
    error: Optional[str] = None
    step: Optional[PhaseName] = None
    feedback: Optional[str] = None
    notices: list[str] = Field(default_factory=list)  # plain-words messages for the reviewer (blocked, slow, skipped)
