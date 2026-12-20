"""What is saved: no page text, short quotes only, no personal data."""
import json
import re
from types import SimpleNamespace as NS

from atlas.v2 import assess, extract, planner, report, review
from atlas.v2.engine import Engine
from atlas.v2.models import Decision, Document
from atlas.v2.profile import Profile
from atlas.v2.registry import Registry
from atlas.v2.store import JobStore, MemoryBackend

PAGE = ("Rotodyne Example was founded in 2016. Rotodyne Example is headquartered in Espoo, Finland. "
        "Contact our CEO Jane Doe at jane.doe@rotodyne.example.com or call +358 40 123 4567. "
        + "Filler sentence about nothing in particular. " * 80
        + "Rotodyne Example holds 15 granted patents.")


def run_to_done():
    backend = MemoryBackend()
    steps = NS(planner=planner, extract=extract, assess=assess, review=review, report=report,
               research=NS(collect=lambda job, feedback=None: [
                   Document(doc_id="d1", url="https://rotodyne.example.com/about", title="About",
                            channel="own_site", text=PAGE)]))
    e = Engine(JobStore(backend), Profile(), steps, Registry(backend, refused=lambda: set()), background=False)
    job = e.create_job("Rotodyne Example", "rotodyne.example.com")
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        job = e.decide(job.job_id, Decision(checkpoint=cp, action="approve"))
    assert job.status == "DONE"
    return job, backend


def saved_text(backend):
    return "\n".join(json.dumps(backend.read(p)) for p in backend._data)


def test_no_page_text_is_saved():
    job, backend = run_to_done()
    raw = saved_text(backend)
    assert "Filler sentence about nothing" not in raw and '"text"' not in raw


def test_quotes_are_short():
    job, backend = run_to_done()
    saved = backend.read(f"v2/jobs/{job.job_id}.json") if f"v2/jobs/{job.job_id}.json" in backend._data else None
    points = (saved or {}).get("data_points") or [p.model_dump() for p in job.data_points]
    assert points and all(len(p["quote"] or "") <= 200 for p in points)


def test_no_email_or_phone_or_name_of_a_person_is_saved():
    job, backend = run_to_done()
    raw = saved_text(backend)
    assert not re.search(r"[\w.]+@[\w.]+\.\w+", raw)
    assert "+358" not in raw and "Jane Doe" not in raw


def test_personal_fields_stay_to_complete():
    job, _ = run_to_done()
    assert job.report.values["ceo"] == "to complete" and job.report.values["contact"] == "to complete"
