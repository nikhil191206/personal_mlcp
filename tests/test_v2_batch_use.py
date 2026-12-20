"""Batch upload and reminders as they are used."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from atlas.v2 import assess, extract, planner, report, review
from atlas.v2.engine import Engine
from atlas.v2.models import Decision
from atlas.v2.profile import Profile
from atlas.v2.registry import Registry
from atlas.v2.store import JobStore, MemoryBackend


def engine():
    b = MemoryBackend()
    steps = NS(planner=planner, extract=extract, assess=assess, review=review, report=report,
               research=NS(collect=lambda job, feedback=None: []))
    return Engine(JobStore(b), Profile(), steps, Registry(b, refused=lambda: set()), background=False)


def test_batch_skips_repeats_and_aliases_and_says_why():
    e = engine()
    out = e.create_jobs(["Ingersoll Rand", "Aeristech", "aeristech", "Ingersoll-Rand", "Rotoboost"],
                        aliases={"ingersoll rand": "Ingersoll Rand", "ingersoll-rand": "Ingersoll Rand"})
    names = [j.company for j in out["created"]]
    assert names == ["Ingersoll Rand", "Aeristech", "Rotoboost"]
    assert len(out["skipped"]) == 2 and all(s.get("reason") for s in out["skipped"])
    again = e.create_jobs(["Aeristech", "Hyperloop TT"])
    assert [j.company for j in again["created"]] == ["Hyperloop TT"]
    assert "already has a job" in again["skipped"][0]["reason"]


def test_a_waiting_job_is_overdue_after_12_hours_and_is_never_approved_by_waiting():
    e = engine(); job = e.create_job("A")
    assert job.status == "AWAITING_CP1" and e.overdue() == []
    later = datetime.now(timezone.utc) + timedelta(hours=13)
    assert [j.job_id for j in e.overdue(later)] == [job.job_id]
    much_later = datetime.now(timezone.utc) + timedelta(days=30)
    assert e.overdue(much_later) and e.get_job(job.job_id).status == "AWAITING_CP1"
    assert e.get_job(job.job_id).decisions == []


def test_a_finished_job_is_not_overdue():
    e = engine(); job = e.create_job("A")
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        e.decide(job.job_id, Decision(checkpoint=cp, action="approve"))
    assert e.overdue(datetime.now(timezone.utc) + timedelta(days=3)) == []
