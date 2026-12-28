"""atlas/v2/assess.py: draft answers and TRL from data points only (sachi.md Task 5)."""
import textwrap

import pytest

from atlas.v2 import assess as A
from atlas.v2 import fields as F
from tests.fixtures.v2_sample_job import SITE, dp

RULES = textwrap.dedent("""
    levels:
""" + "".join(f"""
      - level: {n}
        official_meaning: "Meaning {n}"
        suggestive_keywords: [{kw}]
""" for n, kw in [(1, '"basic principles observed"'), (2, '"concept formulated"'), (3, '"proof of concept"'),
                  (4, '"validated in lab"'), (5, '"relevant environment"'), (6, '"beta testing"'),
                  (7, '"pilot customer", "field pilot"'), (8, '"ce marked"'), (9, '"commercial fleet"')]))


@pytest.fixture
def rules(tmp_path):
    path = tmp_path / "trl.yaml"
    path.write_text(RULES, encoding="utf-8")
    return path


def q(text, url, **kw):
    return dp("operating_principle", "x", url, text, **kw)


def test_highest_supported_level_wins(rules):
    pts = [q("The unit is in beta testing at our site.", f"{SITE}/a"),
           q("Acme delivered to a pilot customer in Ohio.", "https://news.example.org/a"),
           q("A second field pilot started in Texas.", "https://trade.example.net/b")]
    out = A.assess_parts(pts, SITE, rules_path=rules)
    assert out["trl"] == 7 and out["is_draft"] is True
    assert "TRL 7 (Meaning 7)" in out["trl_reason"] and "news.example.org" in out["trl_reason"]
    maturity = out["answers"]["maturity"]
    assert maturity.startswith("Draft: TRL 7 (Meaning 7)") and "https://news.example.org/a" in maturity


def test_level_7_needs_two_sites_and_one_independent(rules):
    own_only = [q("A pilot customer runs it.", f"{SITE}/a"), q("Another field pilot.", f"{SITE}/b")]
    assert A.assess_parts(own_only, SITE, rules_path=rules)["trl"] is None
    one_site = [q("A pilot customer runs it.", "https://news.example.org/a")]
    assert A.assess_parts(one_site, SITE, rules_path=rules)["trl"] is None


def test_no_evidence_means_no_trl(rules):
    out = A.assess_parts([q("We make great machines.", f"{SITE}/a")], SITE, rules_path=rules)
    assert out["trl"] is None and out["trl_reason"].startswith("No TRL") and F.TO_COMPLETE in out["trl_reason"]
    assert out["answers"]["maturity"] == F.TO_COMPLETE


def test_rejected_blocked_and_dropped_sources_never_count(rules):
    pts = [q("Proof of concept shown.", "https://a.example.org/x", citation="rejected"),
           q("Proof of concept shown.", "https://b.example.org/x", domain_status="blocked")]
    assert A.assess_parts(pts, SITE, rules_path=rules)["trl"] is None
    pts = [q("Proof of concept shown.", "https://c.example.org/x")]
    assert A.assess_parts(pts, SITE, rules_path=rules)["trl"] == 3
    assert A.assess_parts(pts, SITE, feedback="ignore c.example.org", rules_path=rules)["trl"] is None


def test_negative_keywords_block_a_level(tmp_path):
    path = tmp_path / "trl.yaml"
    path.write_text(RULES.replace('suggestive_keywords: ["proof of concept"]',
                                  'suggestive_keywords: ["proof of concept"]\n    negative_keywords: ["planned"]'),
                    encoding="utf-8")
    pts = [q("A proof of concept is planned for 2027.", "https://c.example.org/x")]
    assert A.assess_parts(pts, SITE, rules_path=path)["trl"] is None


def test_answers_cover_assessment_fields_from_data_only(rules):
    pts = [dp("efficiency", "90 to 95%", f"{SITE}/t", "Efficiency is 90 to 95%."),
           dp("looking_for", "pilot partners", f"{SITE}/t", "We are looking for pilot partners.")]
    answers = A.assess_parts(pts, SITE, rules_path=rules)["answers"]
    assert set(answers) == {f.field_id for f in F.FIELDS if f.filled_by == "assessment"}
    assert "90 to 95%" in answers["advantages"] and "pilot partners" in answers["collaboration_view"]
    assert answers["competitors"] == F.TO_COMPLETE


def test_missing_or_bad_rules_file_is_a_clear_error(tmp_path):
    with pytest.raises(A.TrlRulesError, match="Parth"):
        A.load_trl_rules(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("levels:\n  - level: 1\n    suggestive_keywords: [a]\n", encoding="utf-8")
    with pytest.raises(A.TrlRulesError, match="levels must be 1 to 9"):
        A.load_trl_rules(bad)


def test_parths_draft_file_loads_when_present():
    if not A.TRL_RULES.exists():
        pytest.skip("config/v2/trl.yaml not merged yet")
    rules = A.load_trl_rules()
    assert sorted(rules) == list(range(1, 10))


def test_every_written_answer_is_marked_draft_and_carries_its_links(rules):
    pts = [dp("efficiency", "90 to 95%", f"{SITE}/t", "Efficiency is 90 to 95%."),
           dp("lifetime", "25 years", "https://news.example.org/l", "A design life of 25 years."),
           dp("looking_for", "pilot partners", f"{SITE}/t", "We are looking for pilot partners.")]
    answers = A.assess_parts(pts, SITE, rules_path=rules)["answers"]
    written = {k: v for k, v in answers.items() if v != F.TO_COMPLETE}
    assert set(written) == {"advantages", "collaboration_view"}
    assert all(v.startswith("Draft: ") for v in written.values())
    assert f"90 to 95% ({SITE}/t)" in answers["advantages"] and "25 years (https://news.example.org/l)" in answers["advantages"]
    assert f"pilot partners ({SITE}/t)" in answers["collaboration_view"]
    assert "Atlas Copco has to" in answers["advantages"]          # the judgement is not made here


def test_a_value_without_a_link_is_still_written_but_a_rejected_one_is_not(rules):
    pts = [dp("efficiency", "70%", "", "Efficiency is 70%."),
           dp("lifetime", "25 years", "https://x.example.org/l", "Life of 25 years.", citation="rejected")]
    answers = A.assess_parts(pts, SITE, rules_path=rules)["answers"]
    assert "efficiency 70%." in answers["advantages"] and "25 years" not in answers["advantages"]


# ---------- Parth's three manual examples (config/v2/trl.yaml) ----------

def _manual_examples():
    import json
    import yaml
    if not A.TRL_RULES.exists():
        return []
    data = yaml.safe_load(A.TRL_RULES.read_text(encoding="utf-8")) or {}
    out = []
    for ex in data.get("manual_validation_examples") or []:
        evidence = ex["observed_evidence"]
        evidence = json.loads(evidence) if isinstance(evidence, str) else evidence
        out.append((ex["company"], ex["official_website"], ex["assessed_trl"], evidence))
    return out


@pytest.mark.parametrize("company, website, manual, evidence", _manual_examples() or [("none", "", 0, [])])
def test_rules_never_rate_above_the_manual_example_and_carnot_matches(company, website, manual, evidence):
    """Scored on the manual claims as if they were quotes. The rules must not over-rate any example. Carnot has
    one agreeing level; REJOOL and Hydrostor give None because their evidence is from their own site only (levels
    7 to 9 need an independent source) and Hydrostor's wording hits no keyword: see docs/v2/extraction_results.md."""
    if not manual:
        pytest.skip("config/v2/trl.yaml has no manual_validation_examples")
    points = [{"field_id": "maturity", "value": "x", "source_url": e["source_url"], "quote": e["claim"],
               "citation": "pending", "domain_status": "new"} for e in evidence]
    trl, _ = A.score_trl(points, website, A.load_trl_rules())
    assert trl is None or trl <= manual
    if company.startswith("Carnot"):
        assert trl == manual == 6
