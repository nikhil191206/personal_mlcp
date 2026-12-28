"""atlas/v2/review.py: confidence, conflicts and website status (sachi.md Task 4)."""
from atlas.v2 import review as V
from tests.fixtures.v2_sample_job import SITE, dp

STATUS = {"blocked.example.net": "blocked", "trusted.example.org": "trusted"}


def status(url):
    return STATUS.get(V._host(url) if hasattr(V, "_host") else url, "new")


def p(field, value, url, citation="pending"):
    return dp(field, value, url, f"{value} quote", confidence="low", domain_status="new", citation=citation)


def test_official_source_is_high_and_single_other_site_medium():
    out = V.review_points([p("founded", "2016", f"{SITE}/about"), p("employees", "48", "https://news.example.org/x")],
                          SITE, status=status)
    assert [d["confidence"] for d in out] == ["high", "medium"]
    assert all(d["domain_status"] == "new" for d in out)


def test_two_independent_sites_agreeing_are_high():
    out = V.review_points([p("employees", "1,200", "https://a.example.org/x"),
                           p("employees", "1200", "https://b.example.net/y")], SITE, status=status)
    assert [d["confidence"] for d in out] == ["high", "high"] and not any(d["conflict"] for d in out)


def test_same_site_twice_is_not_independent():
    out = V.review_points([p("employees", "48", "https://a.example.org/x"),
                           p("employees", "48", "https://www.a.example.org/y")], SITE, status=status)
    assert [d["confidence"] for d in out] == ["medium", "medium"]


def test_conflict_marks_all_and_keeps_both():
    out = V.review_points([p("employees", "48", "https://a.example.org/x"),
                           p("employees", "55", f"{SITE}/careers")], SITE, status=status)
    assert len(out) == 2 and all(d["conflict"] for d in out)


def test_blocked_and_rejected_stay_visible_but_unused_trusted_is_high():
    out = V.review_points([p("founded", "2016", "https://blocked.example.net/x"),
                           p("founded", "2016", "https://news.example.org/x", citation="rejected"),
                           p("location", "Espoo", "https://trusted.example.org/x")], SITE, status=status)
    assert len(out) == 3                                             # nothing is dropped
    assert (out[0]["domain_status"], out[0]["confidence"]) == ("blocked", "low")
    assert (out[1]["citation"], out[1]["confidence"]) == ("rejected", "low")
    assert out[2]["domain_status"] == "trusted" and out[2]["confidence"] == "high"
    assert not any(d["conflict"] for d in out)
    assert V.unused_reasons(out) == [
        {"field_id": "founded", "source_url": "https://blocked.example.net/x", "reason": "blocked site"},
        {"field_id": "founded", "source_url": "https://news.example.org/x", "reason": "rejected citation"}]


def test_unused_points_do_not_count_as_agreement_or_conflict():
    out = V.review_points([p("employees", "48", "https://a.example.org/x"),
                           p("employees", "99", "https://blocked.example.net/x")], SITE, status=status)
    assert [d["conflict"] for d in out] == [False, False]
    assert [d["confidence"] for d in out] == ["medium", "low"]


def test_feedback_marks_a_site_rejected_and_keeps_the_point():
    assert V.dropped_sites("Please drop news.example.org, it is a blog.") == {"example.org"}
    out = V.review_points([p("founded", "2016", "https://news.example.org/x"), p("location", "Espoo", f"{SITE}/a")],
                          SITE, feedback="drop news.example.org", status=status)
    assert [d["field_id"] for d in out] == ["founded", "location"]
    assert out[0]["citation"] == "rejected" and out[0]["confidence"] == "low"
    assert out[1]["citation"] == "pending"


def test_fields_that_can_hold_several_values_never_conflict():
    out = V.review_points([p("investors", "Alpha Ventures", "https://a.example.org/x"),
                           p("investors", "Beta Capital", "https://b.example.net/y"),
                           p("operating_conditions", "700 bar", "https://a.example.org/x"),
                           p("operating_conditions", "40 to 70 °C", "https://a.example.org/x"),
                           p("investment", "EUR 8.5 million", "https://a.example.org/x"),
                           p("investment", "EUR 12 million", "https://b.example.net/y")], SITE, status=status)
    assert not any(d["conflict"] for d in out)


def test_a_place_agrees_with_its_fuller_form_but_two_places_conflict():
    same = V.review_points([p("location", "Cambridge, Massachusetts, USA", f"{SITE}/about"),
                           p("location", "Cambridge, Massachusetts", "https://news.example.org/x")], SITE, status=status)
    assert not any(d["conflict"] for d in same) and same[1]["confidence"] == "high"   # two sites agree: raised
    other = V.review_points([p("location", "Cambridge, UK", f"{SITE}/about"),
                             p("location", "Cambridge, Massachusetts", "https://news.example.org/x")], SITE, status=status)
    assert all(d["conflict"] for d in other)


def test_two_new_sites_agreeing_raise_medium_to_high_and_no_source_stays_low():
    out = V.review_points([p("founded", "2016", "https://a.example.org/x"),
                           p("founded", "2016", "https://b.example.net/y")], SITE, status=status)
    assert [d["confidence"] for d in out] == ["high", "high"]
    no_source = dp("founded", "2016", "", "q", confidence="low", domain_status="new", citation="pending")
    out = V.review_points([no_source, p("founded", "2016", "https://b.example.net/y")], SITE, status=status)
    assert out[0]["confidence"] == "low"


def test_site_of_country_domains():
    assert V.site_of("https://news.bbc.co.uk/x") == "bbc.co.uk"
    assert V.site_of("https://www.example.com/x") == "example.com"
