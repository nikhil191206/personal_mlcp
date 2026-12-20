"""The Version 2 engine: runs a job step by step and pauses at the four checkpoints. Owner: Ragini.

    name -> PLAN -[CP1]-> RESEARCH + EXTRACT -[CP2]-> ASSESS + REVIEW -[CP3]-> REPORT -[CP4]-> DONE

At a checkpoint the job pauses (status AWAITING_CPn, or AWAITING_APPROVAL for CP4) and no worker is held. A person
then approves, edits and approves, or rejects with feedback (only that step runs again, up to max_reruns times).
CP1 to CP3 can be on, auto or off in the profile. CP4 is always on. Waiting never approves anything.
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable, Optional

from atlas.v2 import batch
from atlas.v2.models import WAITING, Decision, Job, PhaseName
from atlas.v2.profile import CONF_ORDER, Profile, load_profile
from atlas.v2.registry import Registry, family, set_default
from atlas.v2.store import Backend, JobStore, VolumeBackend

PHASES: list[str] = ["plan", "research", "assess", "report"]
CP_AFTER = {"plan": "CP1", "research": "CP2", "assess": "CP3", "report": "CP4"}
PHASE_OF = {cp: ph for ph, cp in CP_AFTER.items()}
STATUS_OF = {"CP1": "AWAITING_CP1", "CP2": "AWAITING_CP2", "CP3": "AWAITING_CP3", "CP4": "AWAITING_APPROVAL"}
CP_OF_STATUS = {v: k for k, v in STATUS_OF.items()}


class EngineError(Exception):
    """A plain-words message that is safe to show to the person using the web app."""


def _steps() -> SimpleNamespace:
    from atlas.v2 import assess, extract, planner, report, research, review
    return SimpleNamespace(planner=planner, research=research, extract=extract, assess=assess, review=review,
                           report=report)


class Engine:
    def __init__(self, store: Optional[JobStore] = None, profile: Optional[Profile] = None,
                 steps: Optional[SimpleNamespace] = None, registry: Optional[Registry] = None,
                 background: bool = False) -> None:
        self.store = store or JobStore()
        self.profile = profile or load_profile()
        self._steps = steps
        self.registry = registry or Registry(self.store.backend)
        set_default(self.registry)  # the review step reads the same registry
        self.background = background
        self._lock = threading.RLock()
        self._threads: dict[str, threading.Thread] = {}

    @property
    def steps(self) -> SimpleNamespace:
        if self._steps is None:
            self._steps = _steps()
        return self._steps

    # ---------- reading ----------
    def get_job(self, job_id: str) -> Job:
        try:
            return self.store.load(job_id)
        except KeyError:
            raise EngineError("This job was not found.")

    def list_jobs(self) -> list[Job]:
        return self.store.list_all()

    def overdue(self, now: Optional[datetime] = None) -> list[Job]:
        return batch.overdue(self.list_jobs(), self.profile.reminder_hours, now)

    # ---------- creating ----------
    def create_job(self, company: str, website: Optional[str] = None, focus: Optional[str] = None,
                   start: bool = True) -> Job:
        company = (company or "").strip()
        if not company:
            raise EngineError("Please enter the startup's name.")
        website = (website or "").strip() or None
        if website:
            if "://" not in website:
                website = "https://" + website
            from urllib.parse import urlsplit
            parts = urlsplit(website)
            if parts.scheme not in ("http", "https") or not parts.hostname or "." not in parts.hostname:
                raise EngineError("The website address does not look right. Example: https://example.com")
        job = self.store.save(Job(company=company[:120], website=website, focus=(focus or "").strip()[:300] or None))
        if start:
            self._begin(job, "plan")
        return self.get_job(job.job_id)

    def create_jobs(self, names: list[str], website: Optional[str] = None, focus: Optional[str] = None,
                    aliases: Optional[dict] = None) -> dict:
        """One job per company. Repeated names and companies that already have a job are skipped and listed."""
        active = [j.company for j in self.list_jobs() if j.status != "FAILED"]
        kept, removed = batch.dedupe(names, aliases, existing=active)
        if not kept and not removed:
            raise EngineError("Please give at least one startup name.")
        return {"created": [self.create_job(n, website, focus) for n in kept], "skipped": removed}

    # ---------- running ----------
    def _begin(self, job: Job, phase: str, feedback: Optional[str] = None, only: Optional[list[str]] = None) -> None:
        with self._lock:
            job.status, job.step, job.error, job.feedback = "RUNNING", phase, None, feedback
            self.store.save(job)
        if self.background:
            t = threading.Thread(target=self._run, args=(job.job_id, phase, feedback, only), daemon=True)
            self._threads[job.job_id] = t
            t.start()
        else:
            self._run(job.job_id, phase, feedback, only)

    def wait(self, job_id: str, timeout: float = 30) -> None:
        t = self._threads.get(job_id)
        if t:
            t.join(timeout)

    def _run_phase(self, job: Job, phase: str, feedback: Optional[str]) -> None:
        s = self.steps
        if phase == "plan":
            job.plan = s.planner.plan(job, feedback)
        elif phase == "research":
            job.documents = s.research.collect(job, feedback)
            job.data_points = s.extract.extract(job, job.documents)
        elif phase == "assess":
            job.assessment = s.assess.assess(job, feedback)
            job.data_points = s.review.review(job, feedback)
        elif phase == "report":
            job.report = s.report.build(job)
        else:  # pragma: no cover
            raise EngineError(f"unknown step {phase}")

    def _run(self, job_id: str, phase: str, feedback: Optional[str], only: Optional[list[str]]) -> None:
        """Runs `phase` (or just the phases in `only`), then pauses or carries on."""
        job = self.store.load(job_id)
        queue = list(only) if only else [phase]
        origin = CP_AFTER[phase] if not only else "CP4"
        try:
            while queue:
                ph = queue.pop(0)
                job.step = ph
                self._run_phase(job, ph, feedback)
                feedback = None
                self.store.save(job)
                if only:
                    continue
                cp = CP_AFTER[ph]
                if self._auto_passes(job, cp):
                    job.decisions.append(Decision(checkpoint=cp, action="approve", by="auto",
                                                  feedback=f"{self.profile.mode(cp)} mode"))
                    queue.append(PHASES[PHASES.index(ph) + 1])
                    continue
                job.status = STATUS_OF[cp]
                self.store.save(job)
                return
            job.status = STATUS_OF[origin]
            self.store.save(job)
        except Exception as exc:  # a failing step is reported, not hidden
            job.status, job.error = "FAILED", (str(exc) or type(exc).__name__)[:500]
            self.store.save(job)

    def _auto_passes(self, job: Job, cp: str) -> bool:
        mode = self.profile.mode(cp)
        if mode == "on":
            return False
        if mode == "off":
            return True
        if cp == "CP1":
            return True
        points = job.data_points
        need = CONF_ORDER[self.profile.auto_confidence]
        return bool(points) and all(CONF_ORDER[p.confidence] >= need and not p.conflict for p in points)

    def retry(self, job_id: str) -> Job:
        with self._lock:
            job = self.get_job(job_id)
            if job.status != "FAILED":
                raise EngineError("Only a failed job can be tried again.")
            self._begin(job, job.step or "plan", job.feedback)
        return self.get_job(job_id)

    def recover(self) -> int:
        """After a restart: jobs that were RUNNING are tried again from their step. Returns how many."""
        n = 0
        for job in self.list_jobs():
            if job.status in ("RUNNING", "QUEUED"):
                self._begin(job, job.step or "plan", job.feedback)
                n += 1
        return n

    # ---------- decisions ----------
    def decide(self, job_id: str, decision: Decision) -> Job:
        with self._lock:
            job = self.get_job(job_id)
            if job.status not in WAITING:
                raise EngineError(f"This job is not waiting for a decision (it is {job.status.replace('_', ' ').lower()}).")
            expected = CP_OF_STATUS[job.status]
            if decision.checkpoint != expected:
                raise EngineError(f"This job is waiting at {expected}, not {decision.checkpoint}.")
            cp = expected
            if cp == "CP4" and self.profile.reviewers and decision.by not in self.profile.reviewers:
                raise EngineError("Only a Reviewer can give the final approval.")
            phase = PHASE_OF[cp]
            if decision.action == "reject":
                if not (decision.feedback or "").strip():
                    raise EngineError("Please write what should change, so the step can be run again.")
                only = None
                if cp == "CP4":
                    only = self._rerun_list(decision)
                    phase = only[0]
                used = job.iterations.get(phase, 0)
                if used >= self.profile.max_reruns:
                    raise EngineError(f"This step has already been run again {used} times (the limit). "
                                      "Edit the result instead, or ask the team to raise the limit.")
                job.iterations[phase] = used + 1
                job.decisions.append(decision)
                self._begin(job, phase, decision.feedback, only)
                return self.get_job(job_id)
            if decision.action == "edit":
                if not decision.edits:
                    raise EngineError("There is nothing to edit. Use approve, or send your changes.")
                self._apply_edits(job, cp, decision.edits, decision.by)
            job.decisions.append(decision)
            if cp == "CP4":
                job.status, job.step = "DONE", None
                self.store.save(job)
                return job
            self._begin(job, PHASES[PHASES.index(phase) + 1])
            return self.get_job(job_id)

    @staticmethod
    def _rerun_list(decision: Decision) -> list[str]:
        asked = (decision.edits or {}).get("rerun") or ["report"]
        bad = [a for a in asked if a not in PHASES]
        if bad:
            raise EngineError(f"Unknown step to run again: {', '.join(map(str, bad))}.")
        return [p for p in PHASES if p in asked]

    def _apply_edits(self, job: Job, cp: str, edits: dict[str, Any], by: str) -> None:
        def strings(key: str) -> list[str]:
            v = edits[key]
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise EngineError(f"'{key}' must be a list of text values.")
            return [x.strip() for x in v if x.strip()]

        if cp == "CP1":
            if not job.plan:
                raise EngineError("There is no plan to edit.")
            for key in ("field_ids", "queries", "channels"):
                if key in edits:
                    setattr(job.plan, key, strings(key))
        elif cp == "CP2":
            drop_docs = set(edits.get("remove_documents") or [])
            drop_pts = {(d.get("field_id"), d.get("source_url")) for d in (edits.get("remove_data_points") or [])}
            job.documents = [d for d in job.documents if d.doc_id not in drop_docs]
            job.data_points = [p for p in job.data_points if (p.field_id, p.source_url) not in drop_pts]
        elif cp == "CP3":
            marks = edits.get("citations") or []
            rejected = False
            for m in marks:
                state = m.get("citation")
                if state not in ("confirmed", "rejected"):
                    raise EngineError("A citation must be marked confirmed or rejected.")
                url = m.get("source_url") or ""
                if state == "confirmed":
                    self.registry.confirm(url, by)
                    for p in job.data_points:
                        if p.field_id == m.get("field_id") and p.source_url == url:
                            p.citation = "confirmed"
                else:
                    self.registry.reject(url, by)
                    rejected = True
            if rejected:  # the family is blocked: its data points go, and the fields are scored again
                job.data_points = [p for p in job.data_points if self.registry.status(p.source_url) != "blocked"]
                job.data_points = self.steps.review.review(job, None)
        elif cp == "CP4":
            if not job.report:
                raise EngineError("There is no report to edit.")
            values = edits.get("values") or {}
            if not isinstance(values, dict):
                raise EngineError("'values' must be a list of field and text pairs.")
            unknown = [k for k in values if k not in job.report.values]
            if unknown:
                raise EngineError(f"Unknown report field: {unknown[0]}.")
            job.report.values.update({k: str(v) for k, v in values.items()})
        self.store.save(job)


_default: Optional[Engine] = None
_default_lock = threading.Lock()


def default_engine() -> Engine:
    """The engine the web app uses: jobs saved in the Databricks Volume, steps running in the background."""
    global _default
    with _default_lock:
        if _default is None:
            _default = Engine(JobStore(VolumeBackend()), background=True)
            _default.recover()
        return _default
