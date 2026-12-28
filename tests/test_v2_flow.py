"""Full-flow integration tests for Atlas Copco Version 2 (parth.md Task 3).

Uses the real integrated components:
    - Engine (`atlas.v2.engine.Engine`)
    - JobStore(MemoryBackend()) (`atlas.v2.store`)
    - Registry(MemoryBackend()) (`atlas.v2.registry`)
    - Real planner, extract, review, assess, and report modules

Only research is faked (with realistic sentences, grounded URLs, >200-char text, and PII trap sentences)
so no external network calls or Databricks API requests happen during offline testing.
"""
from __future__ import annotations

import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from atlas.v2 import assess, extract, fields as F, llm, planner, report, research, review
from atlas.v2.engine import Engine, EngineError
from atlas.v2.models import Decision, Document
from atlas.v2.profile import Profile, load_profile
from atlas.v2.registry import Registry
from atlas.v2.store import JobStore, MemoryBackend

OWN_SITE = "https://www.nordicair.invalid"
TRADE_URL = "https://tradejournal.invalid/articles/nordicair-screw-compressor"
BLOG_URL = "https://rumorblog.invalid/posts/nordicair-update"
BLOCKED_URL = "https://blockedsite.invalid/news/nordicair"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail immediately if any test attempts to open a network socket."""
    def _blocked_socket(*args, **kwargs):
        raise AssertionError("Network access is prohibited in tests/test_v2_flow.py")

    monkeypatch.setattr(socket, "socket", _blocked_socket)


def make_fake_docs(*, include_conflict: bool = False, include_blocked: bool = False) -> list[Document]:
    """Deterministic fake research output with extractable facts, long sentences, and PII traps."""
    own_text = (
        "NordicAir Compressors AB is headquartered in Gothenburg, Sweden. "
        "The company is a spin-off founded in 2019 to build oil-free rotary screw compressors for process plants. "
        "Our core engineering team of 38 engineers and staff holds 12 granted patents covering rotor sealing, "
        "and our flagship dry-screw unit operates at 10 bar with continuous industrial duty cycle across pilot "
        "installations in Nordic manufacturing facilities. "
        "For product inquiries contact Jane Doe at jane.doe@nordicair.example.com or +1-555-010-9988."
    )
    trade_text = (
        "NordicAir Compressors AB is headquartered in Gothenburg, Sweden during current beta testing of its compressor. "
        "NordicAir Compressors AB holds 12 granted patents. "
        "NordicAir Compressors AB employs 38 people across its Gothenburg facility."
    )
    blog_text = (
        "NordicAir Compressors AB is based in Munich, Germany and employs 95 people."
        if include_conflict
        else "NordicAir Compressors AB is based in Gothenburg, Sweden."
    )
    docs = [
        Document(
            doc_id="doc_own",
            url=f"{OWN_SITE}/about",
            title="About NordicAir Compressors",
            channel="own_site",
            published_at="2026-10-15",
            text=own_text,
        ),
        Document(
            doc_id="doc_trade",
            url=TRADE_URL,
            title="NordicAir Advances Oil-Free Screw Compressor",
            channel="news_mentions",
            published_at="2026-11-05",
            text=trade_text,
        ),
        Document(
            doc_id="doc_blog",
            url=BLOG_URL,
            title="NordicAir Industry Note",
            channel="news_mentions",
            published_at="2026-11-10",
            text=blog_text,
        ),
    ]
    if include_blocked:
        docs.append(
            Document(
                doc_id="doc_blocked",
                url=BLOCKED_URL,
                title="Blocked Site Mention",
                channel="news_mentions",
                published_at="2026-11-12",
                text="NordicAir Compressors AB has 999 employees and holds 888 patents.",
            )
        )
    return docs


def make_engine(
    *,
    profile: Profile | None = None,
    include_conflict: bool = False,
    include_blocked: bool = False,
    refused_families: set[str] | None = None,
) -> tuple[Engine, MemoryBackend, Registry, dict[str, list[str | None]]]:
    backend = MemoryBackend()
    store = JobStore(backend)
    registry = Registry(backend, refused=lambda: set(refused_families or set()))
    calls: dict[str, list[str | None]] = {
        "plan": [],
        "research": [],
        "extract": [],
        "assess": [],
        "review": [],
        "build": [],
    }

    def wrapped_plan(job, feedback=None):
        calls["plan"].append(feedback)
        return planner.plan(job, feedback)

    def wrapped_collect(job, feedback=None):
        calls["research"].append(feedback)
        docs = make_fake_docs(include_conflict=include_conflict, include_blocked=include_blocked)
        # Apply registry blocking just like atlas.v2.research.collect does on real runs
        return [d for d in docs if registry.status(d.url) != "blocked"]

    def wrapped_extract(job, documents):
        calls["extract"].append(None)
        return extract.extract(job, documents)

    def wrapped_assess(job, feedback=None):
        calls["assess"].append(feedback)
        return assess.assess(job, feedback)

    def wrapped_review(job, feedback=None):
        calls["review"].append(feedback)
        return review.review(job, feedback)

    def wrapped_build(job):
        calls["build"].append(None)
        return report.build(job)

    steps = NS(
        planner=NS(plan=wrapped_plan),
        research=NS(collect=wrapped_collect),
        extract=NS(extract=wrapped_extract),
        assess=NS(assess=wrapped_assess),
        review=NS(review=wrapped_review),
        report=NS(build=wrapped_build, export=report.export),
    )
    engine = Engine(store=store, profile=profile or load_profile(), steps=steps, registry=registry, background=False)
    return engine, backend, registry, calls


def d(cp: str, action: str = "approve", **kw) -> Decision:
    return Decision(checkpoint=cp, action=action, **kw)


def _advance_to_cp4(engine: Engine, job_id: str):
    for cp in ("CP1", "CP2", "CP3"):
        engine.decide(job_id, d(cp))
    return engine.get_job(job_id)


# ---------- Scenario 1: Four approvals move job to DONE ----------

def test_01_four_approvals_move_job_to_done():
    engine, backend, _, calls = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE, "oil-free rotary screw")
    assert job.status == "AWAITING_CP1"
    assert job.plan is not None and "patent_count" in job.plan.field_ids

    job = engine.decide(job.job_id, d("CP1"))
    assert job.status == "AWAITING_CP2"
    assert len(job.documents) == 3
    assert len(job.data_points) >= 5

    job = engine.decide(job.job_id, d("CP2"))
    assert job.status == "AWAITING_CP3"
    assert job.assessment is not None
    assert job.assessment.is_draft is True
    assert job.assessment.trl == 6  # "beta testing" in trade article
    assert all(p.confidence in ("high", "medium", "low") for p in job.data_points)

    job = engine.decide(job.job_id, d("CP3"))
    assert job.status == "AWAITING_APPROVAL"
    assert job.report is not None

    job = engine.decide(job.job_id, d("CP4", by="Reviewer"))
    assert job.status == "DONE"

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "DONE"
    assert [x.checkpoint for x in persisted.decisions] == ["CP1", "CP2", "CP3", "CP4"]
    assert {k: len(v) for k, v in calls.items()} == {k: 1 for k in calls}

    # Extracted fields present; unsourced & personal fields remain "to complete"
    vals = persisted.report.values
    assert vals["founded"] == "2019"
    assert vals["company_type"] == "spin-off"
    assert vals["employees"] == "38"
    assert vals["patent_count"] == "12"
    assert "Gothenburg" in vals["location"]
    assert vals["website"] == OWN_SITE
    assert vals["ceo"] == F.TO_COMPLETE
    assert vals["contact"] == F.TO_COMPLETE
    assert vals["revenue"] == F.TO_COMPLETE
    assert vals["product_cost"] == F.TO_COMPLETE

    # Quotes are <= 200 chars, word-for-word in source docs, and persisted JSON has no raw page text
    raw_by_url = {doc.url: " ".join(doc.text.split()) for doc in make_fake_docs()}
    for dp in persisted.data_points:
        assert 0 < len(dp.quote) <= 200
        assert " ".join(dp.quote.split()) in raw_by_url[dp.source_url]
        assert "Jane Doe" not in dp.quote and "jane.doe@" not in dp.quote
    saved_json = backend.read(f"v2/jobs/{job.job_id}.json")
    assert all("text" not in doc for doc in saved_json["documents"])

    # Real export works for PDF, PPTX, DOCX without calling any AI model
    assert llm.is_placeholder() is True
    assert report.export(persisted, "pdf").startswith(b"%PDF")
    assert len(report.export(persisted, "pptx")) > 100
    assert len(report.export(persisted, "docx")) > 100


# ---------- Scenario 2: Reject with feedback reruns only the rejected step ----------

def test_02a_reject_cp1_reruns_only_planner():
    engine, _, _, calls = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    job = engine.decide(job.job_id, d("CP1", "reject", feedback="focus on patents"))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_CP1"
    assert calls["plan"] == [None, "focus on patents"]
    assert calls["research"] == [] and calls["extract"] == []
    assert calls["assess"] == [] and calls["review"] == [] and calls["build"] == []
    assert persisted.plan.field_ids[0] == "patent_count"
    assert persisted.iterations == {"plan": 1}


def test_02b_reject_cp2_reruns_only_research_and_extract():
    engine, _, _, calls = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    engine.decide(job.job_id, d("CP1"))
    job = engine.decide(job.job_id, d("CP2", "reject", feedback="recheck trade sources"))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_CP2"
    assert len(calls["plan"]) == 1
    assert calls["research"] == [None, "recheck trade sources"]
    assert len(calls["extract"]) == 2
    assert calls["assess"] == [] and calls["review"] == [] and calls["build"] == []
    assert persisted.iterations == {"research": 1}


def test_02c_reject_cp3_reruns_only_assess_and_review():
    engine, _, _, calls = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    engine.decide(job.job_id, d("CP1"))
    engine.decide(job.job_id, d("CP2"))
    job = engine.decide(job.job_id, d("CP3", "reject", feedback="drop tradejournal.invalid"))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_CP3"
    assert len(calls["plan"]) == 1 and len(calls["research"]) == 1 and len(calls["extract"]) == 1
    assert calls["assess"] == [None, "drop tradejournal.invalid"]
    assert calls["review"] == [None, "drop tradejournal.invalid"]
    assert calls["build"] == []
    # next stage review rule (Sachi): nothing is dropped; points from the rejected site stay visible, marked low
    dropped = [p for p in persisted.data_points if "tradejournal.invalid" in p.source_url]
    assert all(p.confidence == "low" and not p.conflict for p in dropped)
    assert persisted.iterations == {"assess": 1}


def test_02d_reject_cp4_reruns_only_report_by_default():
    engine, _, _, calls = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    _advance_to_cp4(engine, job.job_id)
    job = engine.decide(job.job_id, d("CP4", "reject", feedback="rebuild layout"))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_APPROVAL"
    assert len(calls["plan"]) == 1 and len(calls["research"]) == 1 and len(calls["extract"]) == 1
    assert len(calls["assess"]) == 1 and len(calls["review"]) == 1
    assert len(calls["build"]) == 2
    assert persisted.iterations == {"report": 1}


# ---------- Scenario 3: Rejection limit enforced ----------

def test_03_rejection_limit_enforced_from_profile():
    profile = load_profile()  # config/v2/profile.yaml sets max_reruns_per_checkpoint = 3
    assert profile.max_reruns == 3
    engine, _, _, calls = make_engine(profile=profile)
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)

    with pytest.raises(EngineError, match="write what should change"):
        engine.decide(job.job_id, d("CP1", "reject"))

    for idx in range(1, 4):
        job = engine.decide(job.job_id, d("CP1", "reject", feedback=f"pass {idx}"))
        assert job.status == "AWAITING_CP1"

    with pytest.raises(EngineError, match="limit"):
        engine.decide(job.job_id, d("CP1", "reject", feedback="pass 4 should fail"))

    persisted = engine.store.load(job.job_id)
    assert persisted.iterations["plan"] == 3
    assert len(calls["plan"]) == 4  # initial + 3 reruns; 4th rejected before execution


# ---------- Scenario 4: CP1 edits preserved ----------

def test_04_cp1_edits_are_preserved():
    engine, _, _, _ = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    edited_fields = ["location", "founded", "patent_count"]
    edited_queries = ['"NordicAir Compressors AB" Gothenburg']
    edited_channels = ["company_website", "sec_edgar"]

    job = engine.decide(
        job.job_id,
        d("CP1", "edit", edits={"field_ids": edited_fields, "queries": edited_queries, "channels": edited_channels}),
    )

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_CP2"
    assert persisted.plan.field_ids == edited_fields
    assert persisted.plan.queries == edited_queries
    assert persisted.plan.channels == edited_channels
    assert persisted.decisions[-1].action == "edit"


# ---------- Scenario 5: CP2 edits and document/point removals preserved ----------

def test_05_cp2_edits_and_removals_preserved_through_done():
    engine, _, _, _ = make_engine(include_conflict=True)
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    job = engine.decide(job.job_id, d("CP1"))

    # Confirm blog point exists before removal
    assert any(p.source_url == BLOG_URL and p.field_id == "location" for p in job.data_points)

    job = engine.decide(
        job.job_id,
        d(
            "CP2",
            "edit",
            edits={
                "remove_documents": ["doc_blog"],
                "remove_data_points": [
                    {"field_id": "location", "source_url": BLOG_URL},
                    {"field_id": "employees", "source_url": BLOG_URL},
                ],
            },
        ),
    )

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_CP3"
    assert all(doc.doc_id != "doc_blog" for doc in persisted.documents)
    assert all(p.source_url != BLOG_URL for p in persisted.data_points)

    # Complete CP3 & CP4 and confirm removed blog values/conflict do not silently reappear
    engine.decide(job.job_id, d("CP3"))
    done = engine.decide(job.job_id, d("CP4"))
    assert done.status == "DONE"
    assert "Munich" not in done.report.values["location"]
    assert "95" not in done.report.values["employees"]


# ---------- Scenario 6: CP3 rejection blocks site family and removes its points ----------

def test_06_cp3_rejection_blocks_site_family_and_removes_points():
    engine, backend, registry, _ = make_engine(include_conflict=True)
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    engine.decide(job.job_id, d("CP1"))
    job = engine.decide(job.job_id, d("CP2"))

    # Conflict initially flagged because Munich (blog) disagrees with Gothenburg (own_site/trade)
    assert any(p.source_url == BLOG_URL for p in job.data_points)
    assert any(p.field_id == "location" and p.conflict for p in job.data_points)

    cites = [
        {"field_id": p.field_id, "source_url": p.source_url, "citation": "rejected"}
        for p in job.data_points
        if p.source_url == BLOG_URL
    ]
    job = engine.decide(job.job_id, d("CP3", "edit", by="Parth", edits={"citations": cites}))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_APPROVAL"
    # Registry state & persistence verified
    assert registry.status("https://www.rumorblog.invalid/another-post") == "blocked"
    assert "rumorblog.invalid" in registry.snapshot()["blocked"]
    assert "rumorblog.invalid" in backend.read("v2/registry.json")["blocked"]

    # Removed points stay gone and conflict clears when conflicting source was blocked
    assert all(p.source_url != BLOG_URL for p in persisted.data_points)
    assert all(p.field_id != "location" or not p.conflict for p in persisted.data_points)
    assert "Munich" not in persisted.report.values["location"]


# ---------- Scenario 7: CP3 confirmation trusts site family ----------

def test_07_cp3_confirmation_trusts_site_family():
    engine, backend, registry, _ = make_engine()
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    engine.decide(job.job_id, d("CP1"))
    job = engine.decide(job.job_id, d("CP2"))

    assert registry.status(TRADE_URL) == "new"
    cites = [
        {"field_id": p.field_id, "source_url": p.source_url, "citation": "confirmed"}
        for p in job.data_points
        if p.source_url == TRADE_URL
    ]
    job = engine.decide(job.job_id, d("CP3", "edit", by="Parth", edits={"citations": cites}))

    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_APPROVAL"
    assert registry.status("https://sub.tradejournal.invalid/new-article") == "trusted"
    assert "tradejournal.invalid" in registry.snapshot()["trusted"]
    assert "tradejournal.invalid" in backend.read("v2/registry.json")["trusted"]

    trade_pts = [p for p in persisted.data_points if p.source_url == TRADE_URL]
    assert trade_pts and all(p.citation == "confirmed" and p.confidence == "high" for p in trade_pts)


# ---------- Scenario 8: Auto and off modes behave correctly ----------

def test_08_auto_and_off_modes_behave_correctly():
    # 8a: shipped profile has auto_approve.enabled: false, so even CP1..CP3 set to "auto" pause as "on"
    shipped = load_profile()
    assert shipped.mode("CP1") == "on"

    # 8b: off/off/auto with consistent high-confidence reviewed points auto-advances CP1..CP3 to CP4
    auto_ok = Profile(checkpoints={"CP1": "off", "CP2": "off", "CP3": "auto"}, auto_confidence="high")
    engine, _, _, _ = make_engine(profile=auto_ok, include_conflict=False)
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    assert job.status == "AWAITING_APPROVAL"
    assert [(dec.checkpoint, dec.by) for dec in job.decisions] == [("CP1", "auto"), ("CP2", "auto"), ("CP3", "auto")]

    # 8c: CP3="auto" pauses at AWAITING_CP3 when real review detects a conflict
    engine_conf, _, _, _ = make_engine(profile=auto_ok, include_conflict=True)
    job_conf = engine_conf.create_job("NordicAir Compressors AB", OWN_SITE)
    assert job_conf.status == "AWAITING_CP3"

    # 8d: CP2="auto" with real extract (pre-review points are "low") pauses at AWAITING_CP2
    cp2_auto = Profile(checkpoints={"CP1": "off", "CP2": "auto"}, auto_confidence="medium")
    engine_cp2, _, _, _ = make_engine(profile=cp2_auto)
    assert engine_cp2.create_job("NordicAir Compressors AB", OWN_SITE).status == "AWAITING_CP2"


# ---------- Scenario 9: CP4 cannot be disabled ----------

def test_09_cp4_cannot_be_disabled_by_profile_or_yaml(tmp_path):
    p_model = Profile(checkpoints={"CP1": "off", "CP2": "off", "CP3": "off", "CP4": "off"})
    assert p_model.mode("CP4") == "on"

    yaml_file = tmp_path / "profile.yaml"
    yaml_file.write_text(
        "schema_version: '1.0'\n"
        "checkpoints:\n"
        "  CP1: {mode: off}\n"
        "  CP2: {mode: off}\n"
        "  CP3: {mode: off}\n"
        "  CP4: {mode: off}\n"
        "auto_approve: {enabled: true, confidence_threshold: 0.9}\n",
        encoding="utf-8",
    )
    p_loaded = load_profile(str(yaml_file))
    assert p_loaded.mode("CP4") == "on"

    engine, _, _, _ = make_engine(profile=p_loaded)
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    # Even with CP1-CP3 skipped and CP4 requested off, Engine stops at AWAITING_APPROVAL (CP4)
    persisted = engine.store.load(job.job_id)
    assert persisted.status == "AWAITING_APPROVAL"
    assert persisted.status != "DONE"


# ---------- Scenario 10: Reviewer verification at CP4 ----------

def test_10_reviewer_verification_at_cp4():
    engine, _, _, _ = make_engine(profile=Profile(reviewers=["AtlasReviewer"]))
    job = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    _advance_to_cp4(engine, job.job_id)

    with pytest.raises(EngineError, match="Reviewer"):
        engine.decide(job.job_id, d("CP4", by="unauthorized_user"))
    assert engine.store.load(job.job_id).status == "AWAITING_APPROVAL"

    done = engine.decide(job.job_id, d("CP4", by="AtlasReviewer"))
    persisted = engine.store.load(job.job_id)
    assert done.status == "DONE" and persisted.status == "DONE"
    assert persisted.decisions[-1].by == "AtlasReviewer"


# ---------- Scenario 11: Timeout never results in automatic approval ----------

def test_11_timeout_never_results_in_automatic_approval():
    profile = load_profile()
    assert profile.reminder_hours == 12
    engine, _, _, _ = make_engine(profile=profile)
    job_cp1 = engine.create_job("NordicAir Compressors AB", OWN_SITE)
    job_cp4 = engine.create_job("Beta Vacuum Oy", "https://www.betavac.invalid")
    _advance_to_cp4(engine, job_cp4.job_id)

    # Backdate both jobs well past the 12-hour reminder window
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for j in (job_cp1, engine.store.load(job_cp4.job_id)):
        j.updated_at = old_ts
        engine.store.backend.write(engine.store._path(j.job_id), j.model_dump(mode="json"))

    future = datetime.now(timezone.utc) + timedelta(hours=1)
    overdue_ids = {j.job_id for j in engine.overdue(now=future)}
    assert {job_cp1.job_id, job_cp4.job_id} == overdue_ids

    # Waiting beyond reminder deadline never changes status or inserts an auto decision
    p1 = engine.store.load(job_cp1.job_id)
    p4 = engine.store.load(job_cp4.job_id)
    assert p1.status == "AWAITING_CP1" and p1.decisions == []
    assert p4.status == "AWAITING_APPROVAL" and [x.checkpoint for x in p4.decisions] == ["CP1", "CP2", "CP3"]


# ---------- Extra compliance & blocked-site isolation checks ----------

def test_12_blocked_and_refused_sites_never_enter_documents_or_points():
    reg_backend = MemoryBackend()
    reg = Registry(reg_backend, refused=lambda: {"refused-source.invalid"})
    reg.reject(BLOCKED_URL)

    def stub_scout(job, profile):
        return {
            "items": [
                NS(source_url=BLOCKED_URL, title="Blocked", source_id="b", published_at="2026-11-01",
                   collected_at="2026-11-02T00:00:00Z"),
                NS(source_url="https://refused-source.invalid/item", title="Refused", source_id="r",
                   published_at="2026-11-01", collected_at="2026-11-02T00:00:00Z"),
                NS(source_url=TRADE_URL, title="Allowed", source_id="t", published_at="2026-11-05",
                   collected_at="2026-11-06T00:00:00Z"),
            ],
            "filings": [],
            "mentions": [],
            "website": OWN_SITE,
            "refused_hosts": {"refused-source.invalid"},
        }

    def stub_reader(docs):
        for doc in docs:
            doc.text = (
                "NordicAir Compressors AB is headquartered in Gothenburg, Sweden."
                if doc.url == TRADE_URL
                else "NordicAir Compressors AB is based in Neverland."
            )
        return docs

    job = NS(company="NordicAir Compressors AB", website=OWN_SITE, plan=None)
    docs = research.collect(job, scout=stub_scout, registry=reg, profile=load_profile(), reader=stub_reader)
    doc_urls = {doc.url for doc in docs}
    assert BLOCKED_URL not in doc_urls
    assert "https://refused-source.invalid/item" not in doc_urls
    assert TRADE_URL in doc_urls

    # Even if an already-extracted blocked point reaches review/report, it is dropped
    pts = [
        {"field_id": "employees", "value": "999", "source_url": BLOCKED_URL,
         "quote": "NordicAir Compressors AB has 999 employees.", "citation": "pending", "domain_status": "new"},
        {"field_id": "employees", "value": "38", "source_url": TRADE_URL,
         "quote": "NordicAir Compressors AB employs 38 people across its Gothenburg facility.",
         "citation": "pending", "domain_status": "new"},
    ]
    reviewed = review.review_points(pts, OWN_SITE, status=reg.status)
    # next stage review rule (Sachi): the blocked point is kept visible but marked blocked, low, and never used
    assert {p["value"]: p["domain_status"] for p in reviewed} == {"999": "blocked", "38": "new"}
    assert [p["confidence"] for p in reviewed if p["value"] == "999"] == ["low"]
    built = report.build_parts(reviewed)
    assert built["values"]["employees"] == "38"
    assert built["values"]["ceo"] == F.TO_COMPLETE and built["values"]["contact"] == F.TO_COMPLETE
