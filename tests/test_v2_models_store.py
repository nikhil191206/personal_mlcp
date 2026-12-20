import pytest

from atlas.v2.models import DataPoint, Document, Job, Report
from atlas.v2.store import JobStore, MemoryBackend


def test_job_roundtrip_and_text_is_never_saved():
    job = Job(company="ABC Compressors", documents=[Document(doc_id="d1", url="https://a.com/x", channel="news", text="SECRET PAGE TEXT")])
    dumped = job.model_dump(mode="json")
    assert "text" not in dumped["documents"][0]
    assert Job.model_validate(dumped).company == "ABC Compressors"


def test_quote_is_cut_to_200_characters():
    p = DataPoint(field_id="founded", value="2015", source_url="https://a.com", quote="x" * 500)
    assert len(p.quote) == 200


def test_store_saves_loads_and_lists_newest_first():
    store = JobStore(MemoryBackend())
    a = store.save(Job(company="A", created_at="2026-12-01T00:00:00Z"))
    b = store.save(Job(company="B", created_at="2026-12-02T00:00:00Z"))
    assert store.load(a.job_id).company == "A"
    assert [j.company for j in store.list_all()] == ["B", "A"]
    assert b.job_id != a.job_id


def test_store_refuses_bad_ids_and_missing_jobs():
    store = JobStore(MemoryBackend())
    with pytest.raises(KeyError):
        store.load("../../etc/passwd")
    with pytest.raises(KeyError):
        store.load("job_20260101T000000Z_abcd")


def test_report_and_trl_limits():
    with pytest.raises(Exception):
        from atlas.v2.models import Assessment
        Assessment(trl=10)
    assert Report().values == {}
