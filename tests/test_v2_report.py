"""atlas/v2/report.py: the one-page report (PPTX, PDF) and the Word research brief (sachi.md Tasks 2 and 6).
The job is a plain stand-in (tests/fixtures/v2_sample_job.py) because atlas.v2.models is not merged yet."""
import types
from io import BytesIO

import pytest

from atlas.v2 import fields as F
from atlas.v2 import report as R
from tests.fixtures.v2_sample_job import SITE, dp, sample_job


def _job_with_report(**over):
    job = sample_job(**over)
    job.report = types.SimpleNamespace(**R.build_parts(job.data_points, job.assessment, today="2026-12-18"))
    return job


def test_every_field_gets_a_value():
    parts = R.build_parts(sample_job().data_points, sample_job().assessment, today="2026-12-18")
    assert set(parts["values"]) == set(F.FIELD_IDS)
    assert all(parts["values"].values())


def test_personal_fields_always_to_complete():
    points = sample_job().data_points + [dp("ceo", "Somebody", f"{SITE}/team", "Somebody is the CEO."),
                                         dp("contact", "x@example.com", f"{SITE}/contact", "Mail x@example.com")]
    values = R.build_parts(points, sample_job().assessment)["values"]
    assert values["ceo"] == values["contact"] == F.TO_COMPLETE


def test_rejected_and_blocked_never_shown():
    values = R.build_parts(sample_job().data_points, sample_job().assessment)["values"]
    assert values["revenue"] == F.TO_COMPLETE            # only a rejected citation
    assert values["customers"] == F.TO_COMPLETE          # only a blocked site


def test_conflict_shows_both_values_best_first():
    values = R.build_parts(sample_job().data_points, sample_job().assessment)["values"]
    assert values["employees"] == "55 / 48" + R.CONFLICT_MARK    # confirmed + high confidence first


def test_assessment_answers_and_missing_ones():
    values = R.build_parts(sample_job().data_points, sample_job().assessment)["values"]
    assert values["advantages"].startswith("Stated efficiency")
    assert values["competitors"] == F.TO_COMPLETE
    values = R.build_parts(sample_job().data_points, None)["values"]
    assert values["advantages"] == F.TO_COMPLETE


def test_versions_kept_or_started():
    parts = R.build_parts([], None, today="2026-12-18")
    assert parts["versions"] == [{"version": "Original", "changes": "First draft from collected sources",
                                  "name_role": F.TO_COMPLETE, "date": "2026-12-18"}]
    previous = types.SimpleNamespace(versions=[{"version": "Ver 1", "changes": "x", "name_role": "y", "date": "z"}],
                                     logo_path="/l.png", product_image_path="/p.png")
    parts = R.build_parts([], None, previous)
    assert parts["versions"][0]["version"] == "Ver 1" and parts["logo_path"] == "/l.png"


def test_block_lines_shorten_to_fit():
    values = {f: "word " * 80 for f in F.FIELD_IDS}
    lines = R.block_lines("Business and ownership", values, {}, 3.5, 13)
    assert len(lines) == len(F.by_block("Business and ownership"))
    assert all(v.endswith("…") and len(v) <= R.LIMITS[0] for _, v, _ in lines)
    assert sum(R._lines_needed(f"{label}: {v}", 3.5) for label, v, _ in lines) <= 13
    short = R.block_lines("Links", {"website": "https://a.example"}, {}, 3.5, 13)
    assert short[0][1] == "https://a.example" and short[1][1] == F.TO_COMPLETE


def test_pptx_one_slide_with_template_parts():
    from pptx import Presentation
    prs = Presentation(BytesIO(R.export(_job_with_report(), "pptx")))
    assert len(prs.slides) == 1
    texts = " ".join(sh.text_frame.text for sh in prs.slides[0].shapes if sh.has_text_frame)
    assert "Rotodyne Example Oy" in texts
    for block in F.BLOCKS:
        assert F.BLOCK_LABELS[block] in texts
    for hint in F.BLOCK_ATTACHMENTS.values():
        assert hint in texts
    assert "TRL scale" in texts and "Picture of the product" in texts
    assert "Company Logo" not in texts  # the logo place always holds a picture (a logo file or the name as a wordmark)
    assert [sh for sh in prs.slides[0].shapes if sh.shape_type == 13], "no picture for the company logo"
    tables = [sh.table for sh in prs.slides[0].shapes if sh.has_table]
    assert [c.text for c in tables[0].rows[0].cells] == list(F.PAGE["version_columns"])
    links = [r.hyperlink.address for sh in prs.slides[0].shapes if sh.has_text_frame
             for p in sh.text_frame.paragraphs for r in p.runs if r.hyperlink.address]
    assert f"{SITE}/about" in links


def test_pptx_text_stays_inside_each_box_with_long_values():
    from pptx import Presentation
    job = _job_with_report()
    job.report.values = {f: "a very long value " * 40 for f in F.FIELD_IDS}
    prs = Presentation(BytesIO(R.export(job, "pptx")))
    for sh in prs.slides[0].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("▪"):
            width_in = sh.width / 914400
            height_in = sh.height / 914400
            lines = sum(R._lines_needed(p.text, width_in - 0.15) for p in sh.text_frame.paragraphs)
            assert lines * R.LINE_IN <= height_in + 0.01


def _pdf_pages(data: bytes) -> int:
    """Page count without a PDF library: reportlab writes one '/Type /Page' object per page."""
    import re
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


def test_pdf_is_one_page_even_with_long_values():
    job = _job_with_report()
    assert _pdf_pages(R.export(job, "pdf")) == 1
    job.report.values = {f: "a very long value " * 40 for f in F.FIELD_IDS}
    assert _pdf_pages(R.export(job, "pdf")) == 1


def test_docx_brief_has_fields_sources_conflicts_open_items():
    docx = pytest.importorskip("docx")
    doc = docx.Document(BytesIO(R.export(_job_with_report(), "docx")))
    text = "\n".join(p.text for p in doc.paragraphs)
    cells = " ".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    for heading in ("Conflicts", "Sources", "Open items", "Technology readiness (TRL)", "Document versions"):
        assert heading in text
    assert F.get("founded").question in cells and "2016" in cells
    assert "Employees: 55" in text or "Employees: 48" in text
    assert "Who is CEO?" in text and "personal data" in text
    assert "Rejected Corp" not in cells and "EUR 3 million" not in cells


def test_unknown_format():
    with pytest.raises(ValueError, match="pptx, pdf or docx"):
        R.export(_job_with_report(), "xlsx")


def test_group_logo_is_made_visible_on_white():
    png = R.group_logo_png()
    if png is None:
        pytest.skip("web app logo not in this checkout")
    from PIL import Image
    img = Image.open(BytesIO(png)).convert("RGBA")
    assert not any(a and r > 235 and g > 235 and b > 235 for r, g, b, a in img.get_flattened_data())


def test_the_company_logo_is_a_picture_in_every_format_and_never_the_words_company_logo():
    from atlas.v2.report import company_logo, wordmark_png
    job = sample_job()
    assert company_logo(job).startswith(b"\x89PNG")               # no logo file: the name as a wordmark
    assert wordmark_png("A Very Long Startup Name Ltd").startswith(b"\x89PNG")
    pdf = R.export(job, "pdf")
    assert b"Company Logo" not in pdf and len(pdf) > 5000
    from docx import Document
    doc = Document(BytesIO(R.export(job, "docx")))
    assert len(doc.inline_shapes) >= 1                                # the logo picture is in the brief


# ---------- next stage: many filled fields, several values, long names ----------

def _p(field_id, value, url="https://a.example.org/x", **kw):
    return dp(field_id, value, url, f"{value} quote", confidence=kw.pop("confidence", "medium"),
              domain_status="new", citation="pending", **kw)


def test_a_field_that_can_hold_several_values_lists_them_without_a_conflict_mark():
    points = [_p("investors", "Alpha Ventures"), _p("investors", "Beta Capital", "https://b.example.net/y"),
              _p("operating_conditions", "700 bar"), _p("operating_conditions", "40 to 70 °C"),
              _p("investment", "EUR 8.5 million"), _p("investment", "EUR 12 million", "https://b.example.net/y")]
    values = R.build_parts(points, None)["values"]
    assert values["investors"] == "Alpha Ventures; Beta Capital"
    assert values["operating_conditions"] == "700 bar; 40 to 70 °C"
    assert values["investment"] == "EUR 8.5 million; EUR 12 million"
    assert R.CONFLICT_MARK not in "".join(values.values())


def test_at_most_three_values_are_listed_for_a_multi_value_field():
    points = [_p("materials", f"material {i}") for i in range(6)]
    assert R.build_parts(points, None)["values"]["materials"] == "material 0; material 1; material 2"


def test_a_place_and_its_fuller_form_are_listed_once_and_two_places_disagree():
    same = [_p("location", "Cambridge, Massachusetts"), _p("location", "Cambridge, Massachusetts, USA", "https://b.example.net/y")]
    assert R.build_parts(same, None)["values"]["location"] == "Cambridge, Massachusetts, USA"
    other = [_p("location", "Cambridge, UK"), _p("location", "Cambridge, Massachusetts", "https://b.example.net/y")]
    assert R.build_parts(other, None)["values"]["location"] == "Cambridge, UK / Cambridge, Massachusetts" + R.CONFLICT_MARK


def test_docx_lists_points_not_used_with_the_reason_but_not_their_values():
    docx = pytest.importorskip("docx")
    doc = docx.Document(BytesIO(R.export(_job_with_report(), "docx")))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Points not used" in text
    assert "blocked site (https://blocked.example.net/x)" in text
    assert "rejected citation (https://rumours.example.net/x)" in text


def test_docx_keeps_the_full_value_that_the_page_cuts():
    docx = pytest.importorskip("docx")
    job = _job_with_report()
    long_value = "a very long operating description " * 12
    job.data_points = job.data_points + [dp("materials", long_value.strip(), f"{SITE}/m", "quote")]
    job.report = types.SimpleNamespace(**R.build_parts(job.data_points, job.assessment, today="2026-12-21"))
    cells = " ".join(c.text for t in docx.Document(BytesIO(R.export(job, "docx"))).tables for r in t.rows for c in r.cells)
    assert long_value.strip() in cells
    assert _pdf_pages(R.export(job, "pdf")) == 1


def _extracted_job(startup_index, keep=None):
    from atlas.v2 import assess as A
    from atlas.v2 import extract as X
    from atlas.v2 import review as V
    from tests.fixtures.v2_pages import load_startups
    s = load_startups()[startup_index]
    points = X.extract_points(s["company"], s["documents"], s["website"], lambda q: False)
    if keep is not None:
        points = [p for p in points if p["field_id"] in keep]
    points = V.review_points(points, s["website"], status=lambda url: "new")
    job = types.SimpleNamespace(job_id="job_x", company=s["company"], website=s["website"], focus=None,
                                data_points=points, documents=[], report=None)
    job.assessment = types.SimpleNamespace(**A.assess_parts(points, s["website"]))
    job.report = types.SimpleNamespace(**R.build_parts(points, job.assessment, today="2026-12-21"))
    return job


@pytest.mark.parametrize("index, keep", [(0, None), (3, None), (4, {"location", "founded", "employees"}), (4, set())])
def test_reports_from_extracted_runs_fit_one_page_in_every_format(index, keep):
    docx = pytest.importorskip("docx")
    job = _extracted_job(index, keep)
    assert _pdf_pages(R.export(job, "pdf")) == 1
    from pptx import Presentation
    prs = Presentation(BytesIO(R.export(job, "pptx")))
    assert len(prs.slides) == 1
    right, bottom = prs.slide_width, prs.slide_height
    for shape in prs.slides[0].shapes:                     # nothing runs off the slide
        assert shape.left >= 0 and shape.top >= 0 and shape.left + shape.width <= right + 10
        assert shape.top + shape.height <= bottom + 10
    assert docx.Document(BytesIO(R.export(job, "docx"))).tables


def test_report_from_a_full_run_has_many_filled_fields_and_to_complete_for_the_rest():
    values = _extracted_job(0).report.values
    filled = [f for f, v in values.items() if v != F.TO_COMPLETE]
    assert len(filled) >= 20
    assert values["location"] == "Eindhoven, the Netherlands" and values["ceo"] == values["contact"] == F.TO_COMPLETE
    assert values["production_capacity"] == F.TO_COMPLETE         # only a planned capacity in the text
    assert values["competitors"] == F.TO_COMPLETE


def test_a_long_company_name_gets_a_smaller_title_on_the_slide():
    assert R._title_pt("Kelvora Compression B.V.") == 28
    assert R._title_pt("Stress Test Company With A Very Long Name Holdings B.V.") < 28
    assert R._title_pt("X" * 200) == 14
