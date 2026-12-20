"""The parts fit together: Sachi's field list, Nikhil's models, the planner's output and the saved job file."""
from atlas.v2 import fields, planner, report
from atlas.v2.models import DataPoint, Job, Report, ResearchPlan
from atlas.v2.store import JobStore, MemoryBackend


def test_every_field_id_is_accepted_by_a_data_point():
    for fid in fields.FIELD_IDS:
        dp = DataPoint(field_id=fid, value="x", source_url="https://a.example.com/p", quote="x")
        assert dp.field_id == fid


def test_there_are_41_fields_and_the_report_has_exactly_them():
    assert len(fields.FIELD_IDS) == 41 and len(set(fields.FIELD_IDS)) == 41
    r = Report(**report.build_parts([], None, None, today="2026-12-20"))
    assert set(r.values) == set(fields.FIELD_IDS)
    assert all(v == fields.TO_COMPLETE for k, v in r.values.items() if k in fields.PERSONAL_FIELD_IDS)


def test_planner_output_fits_the_plan_model_and_uses_known_field_ids():
    job = Job(company="A")
    plan = planner.plan(job, None)
    assert isinstance(plan, ResearchPlan) and set(plan.field_ids) <= set(fields.FIELD_IDS)


def test_a_full_job_saves_and_loads_back_equal():
    store = JobStore(MemoryBackend())
    job = Job(company="A", website="https://a.example.com")
    job.plan = planner.plan(job, None)
    job.data_points = [DataPoint(field_id="founded", value="2016", source_url="https://a.example.com/about",
                                 quote="A was founded in 2016.")]
    job.report = Report(**report.build_parts(job.data_points, None, None, today="2026-12-20"))
    store.save(job)
    assert store.load(job.job_id) == job
