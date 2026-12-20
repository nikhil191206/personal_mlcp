import pytest

from atlas.v2.engine import Engine, EngineError
from atlas.v2.models import DataPoint, Decision, Document
from atlas.v2.profile import Profile
from atlas.v2.registry import Registry
from atlas.v2.store import JobStore, MemoryBackend
from types import SimpleNamespace as NS
from atlas.v2 import assess, planner, report, review


def fake_research():
    return NS(collect=lambda job, feedback=None: [
        Document(doc_id="d1", url="https://sec.gov/f", title="8-K", channel="sec_edgar",
                 text="ABC Compressors was founded in 2016. ABC Compressors is headquartered in Espoo, Finland."),
        Document(doc_id="d2", url="https://bad.com/p", title="Bad page", channel="news",
                 text="ABC Compressors holds 15 granted patents. ABC Compressors has 48 employees.")])


def make(profile=None, steps=None, background=False):
    backend = MemoryBackend()
    registry = Registry(backend, refused=lambda: set())
    from atlas.v2 import extract
    s = steps or NS(planner=planner, research=fake_research(), extract=extract, assess=assess, review=review, report=report)
    return Engine(JobStore(backend), profile or Profile(), s, registry, background=background)


def d(cp, action="approve", **kw):
    return Decision(checkpoint=cp, action=action, **kw)


def test_name_to_done_with_four_approvals():
    e = make(); job = e.create_job("ABC Compressors", "abc.com", "heat recovery")
    assert job.website == "https://abc.com" and job.status == "AWAITING_CP1" and job.plan
    job = e.decide(job.job_id, d("CP1")); assert job.status == "AWAITING_CP2" and job.documents and job.data_points
    job = e.decide(job.job_id, d("CP2")); assert job.status == "AWAITING_CP3" and job.assessment
    job = e.decide(job.job_id, d("CP3")); assert job.status == "AWAITING_APPROVAL" and job.report
    job = e.decide(job.job_id, d("CP4")); assert job.status == "DONE"
    assert [x.checkpoint for x in e.get_job(job.job_id).decisions] == ["CP1", "CP2", "CP3", "CP4"]
    assert job.report.values["ceo"] == "to complete"


def test_wrong_checkpoint_and_finished_job_are_refused():
    e = make(); job = e.create_job("A")
    with pytest.raises(EngineError, match="waiting at CP1"):
        e.decide(job.job_id, d("CP2"))
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        e.decide(job.job_id, d(cp))
    with pytest.raises(EngineError, match="not waiting"):
        e.decide(job.job_id, d("CP4"))


def test_reject_needs_feedback_runs_only_that_step_again_and_obeys_the_limit():
    calls = []
    steps = NS(planner=NS(plan=lambda job, feedback=None: (calls.append(feedback), planner.plan(job, feedback))[1]),
               research=fake_research(), extract=__import__("atlas.v2.extract", fromlist=["x"]), assess=assess, review=review, report=report)
    e = make(Profile(max_reruns=2), steps); job = e.create_job("A")
    with pytest.raises(EngineError, match="write what should change"):
        e.decide(job.job_id, d("CP1", "reject"))
    job = e.decide(job.job_id, d("CP1", "reject", feedback="focus on patents"))
    assert job.status == "AWAITING_CP1" and calls == [None, "focus on patents"]
    assert job.plan.field_ids[0] == "patent_count" and not job.documents  # research did not run
    e.decide(job.job_id, d("CP1", "reject", feedback="again"))
    with pytest.raises(EngineError, match="limit"):
        e.decide(job.job_id, d("CP1", "reject", feedback="third"))
    assert e.get_job(job.job_id).iterations["plan"] == 2


def test_edit_at_cp1_and_cp2():
    e = make(); job = e.create_job("A")
    with pytest.raises(EngineError, match="nothing to edit"):
        e.decide(job.job_id, d("CP1", "edit"))
    job = e.decide(job.job_id, d("CP1", "edit", edits={"queries": ["only this"]}))
    assert job.plan.queries == ["only this"]
    job = e.decide(job.job_id, d("CP2", "edit", edits={"remove_documents": ["d2"],
                                                       "remove_data_points": [{"field_id": "website", "source_url": "x"}]}))
    assert [x.doc_id for x in job.documents] == ["d1"]


def test_cp3_reject_blocks_the_family_removes_its_points_and_confirm_trusts():
    e = make(); job = e.create_job("A")
    job = e.decide(job.job_id, d("CP1")); job = e.decide(job.job_id, d("CP2"))
    assert {p.source_url for p in job.data_points} == {"https://sec.gov/f", "https://bad.com/p"}
    cites = [{"field_id": p.field_id, "source_url": p.source_url,
              "citation": "rejected" if "bad.com" in p.source_url else "confirmed"} for p in job.data_points]
    job = e.decide(job.job_id, d("CP3", "edit", by="Sachi", edits={"citations": cites}))
    assert {p.source_url for p in job.data_points} == {"https://sec.gov/f"}
    assert all(p.citation == "confirmed" for p in job.data_points)
    assert e.registry.status("https://www.bad.com/other") == "blocked" and e.registry.status("https://sec.gov/z") == "trusted"
    with pytest.raises(EngineError, match="confirmed or rejected"):
        e2 = make(); j2 = e2.create_job("B"); e2.decide(j2.job_id, d("CP1")); e2.decide(j2.job_id, d("CP2"))
        e2.decide(j2.job_id, d("CP3", "edit", edits={"citations": [{"source_url": "u", "citation": "maybe"}]}))


def test_cp4_edit_reject_selected_steps_and_reviewer_role():
    e = make(Profile(reviewers=["Amisha"])); job = e.create_job("A")
    for cp in ("CP1", "CP2", "CP3"):
        e.decide(job.job_id, d(cp))
    with pytest.raises(EngineError, match="Reviewer"):
        e.decide(job.job_id, d("CP4", by="someone"))
    with pytest.raises(EngineError, match="Unknown report field"):
        e.decide(job.job_id, d("CP4", "edit", by="Amisha", edits={"values": {"nope": "x"}}))
    job = e.decide(job.job_id, d("CP4", "reject", by="Amisha", feedback="redo", edits={"rerun": ["assess", "report"]}))
    assert job.status == "AWAITING_APPROVAL" and job.iterations == {"assess": 1}
    job = e.decide(job.job_id, d("CP4", "edit", by="Amisha", edits={"values": {"main_product": "Pump X"}}))
    assert job.status == "DONE" and job.report.values["main_product"] == "Pump X"


def test_auto_and_off_modes_skip_pauses_but_cp4_is_always_on():
    from atlas.v2 import extract
    medium = NS(extract=lambda job, docs: [p.model_copy(update={"confidence": "medium"}) for p in extract.extract(job, docs)])
    steps = NS(planner=planner, research=fake_research(), extract=medium, assess=assess, review=review, report=report)
    p = Profile(checkpoints={"CP1": "off", "CP2": "auto", "CP3": "auto", "CP4": "off"}, auto_confidence="medium")
    job = make(p, steps).create_job("A")
    assert job.status == "AWAITING_APPROVAL"  # ran through CP1 to CP3 by itself; CP4 cannot be switched off
    assert [(x.checkpoint, x.by) for x in job.decisions] == [("CP1", "auto"), ("CP2", "auto"), ("CP3", "auto")]


def test_auto_waits_for_a_person_when_confidence_is_below_the_limit():
    e = make(Profile(checkpoints={"CP1": "off", "CP2": "auto"}, auto_confidence="high"))  # placeholder points are "low"
    assert e.create_job("B").status == "AWAITING_CP2"


def test_a_failing_step_sets_failed_with_a_message_and_can_be_retried():
    state = {"fail": True}
    def research(job, feedback=None):
        if state["fail"]:
            raise RuntimeError("the search service is down")
        return []
    steps = NS(planner=planner, research=NS(collect=research), extract=__import__("atlas.v2.extract", fromlist=["x"]),
               assess=assess, review=review, report=report)
    e = make(steps=steps); job = e.create_job("A"); job = e.decide(job.job_id, d("CP1"))
    assert job.status == "FAILED" and "search service is down" in job.error and job.step == "research"
    state["fail"] = False
    assert e.retry(job.job_id).status == "AWAITING_CP2"
    with pytest.raises(EngineError, match="failed job"):
        e.retry(job.job_id)


def test_background_run_pauses_and_does_not_lose_jobs_on_restart():
    e = make(background=True); job = e.create_job("A"); e.wait(job.job_id)
    assert e.get_job(job.job_id).status == "AWAITING_CP1"
    stuck = e.get_job(job.job_id); stuck.status, stuck.step = "RUNNING", "plan"; e.store.save(stuck)  # as after a crash
    assert e.recover() == 1; e.wait(job.job_id)
    assert e.get_job(job.job_id).status == "AWAITING_CP1"


def test_input_checks_and_batch_with_duplicates():
    e = make()
    with pytest.raises(EngineError, match="name"):
        e.create_job("   ")
    with pytest.raises(EngineError, match="website address"):
        e.create_job("A", "not a site")
    res = e.create_jobs(["Alpha", "Beta", "alpha", "Gamma"], aliases={})
    assert [j.company for j in res["created"]] == ["Alpha", "Beta", "Gamma"] and res["skipped"][0]["name"] == "alpha"
    again = e.create_jobs(["Beta", "Delta"], aliases={})
    assert [j.company for j in again["created"]] == ["Delta"] and again["skipped"][0]["reason"] == "already has a job"
    assert len(e.list_jobs()) == 4
