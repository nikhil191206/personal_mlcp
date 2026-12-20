from datetime import datetime, timedelta, timezone

from atlas.v2.batch import dedupe, overdue, parse_names
from atlas.v2.models import Job

ALIASES = {"abc compressors": "ABC Compressors", "abc compressors inc": "ABC Compressors"}


def test_parse_lines_csv_and_commas():
    assert parse_names("Alpha\nBeta\n\nGamma") == ["Alpha", "Beta", "Gamma"]
    assert parse_names("company,country\nAlpha,US\nBeta,DE") == ["Alpha", "Beta"]
    assert parse_names("Alpha, Beta; Gamma") == ["Alpha", "Beta", "Gamma"]
    assert parse_names("   ") == []


def test_dedupe_uses_aliases_and_existing_jobs():
    kept, removed = dedupe(["ABC Compressors", "ABC Compressors Inc", "Beta Co", "Gamma"], ALIASES, existing=["Gamma"])
    assert kept == ["ABC Compressors", "Beta Co"]
    reasons = {r["name"]: r["reason"] for r in removed}
    assert reasons == {"ABC Compressors Inc": "listed twice", "Gamma": "already has a job"}


def test_overdue_lists_only_waiting_jobs_past_the_limit():
    now = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    old = (now - timedelta(hours=13)).strftime("%Y-%m-%dT%H:%M:%SZ")
    new = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs = [Job(company="A", status="AWAITING_CP1", updated_at=old), Job(company="B", status="AWAITING_CP2", updated_at=new),
            Job(company="C", status="RUNNING", updated_at=old), Job(company="D", status="DONE", updated_at=old)]
    assert [j.company for j in overdue(jobs, 12, now)] == ["A"]
