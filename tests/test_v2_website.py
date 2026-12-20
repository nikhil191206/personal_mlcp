from atlas.v2 import report, review
from atlas.v2.models import DataPoint


def dp(url, value="https://x.example.com", fid="website"):
    return DataPoint(field_id=fid, value=value, source_url=url, quote="q")


def test_www_and_slash_are_the_same_website():
    a, b, c = "https://x.example.com", "https://www.x.example.com", "http://x.example.com/"
    assert review.normalise_value(a) == review.normalise_value(b) == review.normalise_value(c)
    assert review.normalise_value("https://x.example.com/about") != review.normalise_value(a)


def test_review_does_not_flag_www_as_a_conflict():
    pts = review.review_points([dp("https://x.example.com/", "https://x.example.com"),
                                dp("https://x.example.com/about", "https://www.x.example.com")],
                               website="https://x.example.com", status=lambda u: "new")
    assert not any(p.conflict for p in pts)


def test_report_uses_the_address_the_user_gave_when_no_page_says_it():
    parts = report.build_parts([], None, None, today="2026-12-20", website="https://x.example.com")
    assert parts["values"]["website"] == "https://x.example.com"
    assert parts["values"]["ceo"] == "to complete"


def test_a_found_website_wins_over_the_given_one():
    parts = report.build_parts([dp("https://x.example.com/", "https://found.example.com")], None, None,
                               today="2026-12-20", website="https://x.example.com")
    assert parts["values"]["website"] == "https://found.example.com"
