"""Extraction on page texts (tests/fixtures/pages): the citation guard, no wrong values, the field target.

The shipped startups are invented sample texts. When real pages are added with tools/v2_extract_run.py
--save-fixtures, add them to startups.json and expected.json and these tests run on them too."""
import pytest

from atlas.v2 import extract as X
from atlas.v2 import fields as F
from tests.fixtures.v2_pages import load_expected, load_startups

STARTUPS = load_startups()
EXPECTED = load_expected()


def no_pii(_):
    return False


def points_for(startup, pii=no_pii):
    return X.extract_points(startup["company"], startup["documents"], startup["website"], pii)


def filled(points):
    return {p["field_id"] for p in points}


@pytest.mark.parametrize("startup", STARTUPS, ids=lambda s: s["company"])
def test_every_point_passes_the_citation_guard(startup):
    texts = {d.url: d.text for d in startup["documents"]}
    points = points_for(startup)
    assert points
    for p in points:
        assert X.quote_found(p["quote"], texts[p["source_url"]]), p
        assert len(p["quote"]) <= X.QUOTE_MAX
        if p["field_id"] != "website":
            assert p["value"].lower() in p["quote"].lower(), p
        assert p["field_id"] in F.FIELD_IDS and F.get(p["field_id"]).filled_by in ("research", "links")
        assert p["field_id"] not in F.PERSONAL_FIELD_IDS


@pytest.mark.parametrize("startup", STARTUPS, ids=lambda s: s["company"])
def test_no_wrong_values_found_by_hand(startup):
    truth = EXPECTED[startup["company"]]
    wrong = [(p["field_id"], p["value"]) for p in points_for(startup)
             if p["value"] not in truth.get(p["field_id"], [])]
    assert wrong == []


@pytest.mark.parametrize("startup", STARTUPS, ids=lambda s: s["company"])
def test_every_hand_checked_value_is_found(startup):
    found = {(p["field_id"], p["value"]) for p in points_for(startup)}
    missing = [(f, v) for f, values in EXPECTED[startup["company"]].items() for v in values if (f, v) not in found]
    assert missing == []


def test_traps_are_never_extracted():
    never = EXPECTED["traps"]["never"]
    for startup in STARTUPS:
        for p in points_for(startup):
            assert p["value"] not in never.get(p["field_id"], []), (startup["company"], p)


def test_target_15_fields_filled_on_at_least_3_startups():
    counts = {s["company"]: len(filled(points_for(s))) for s in STARTUPS}
    assert sum(1 for n in counts.values() if n >= 15) >= 3, counts


def test_the_location_bug_cases_are_fixed_on_the_pages():
    brine = next(s for s in STARTUPS if s["company"].startswith("Brinecell"))
    places = [p["value"] for p in points_for(brine) if p["field_id"] == "location"]
    assert places == ["Leamington Spa, Warwickshire, UK"]
    for startup in STARTUPS:
        for p in points_for(startup):
            if p["field_id"] == "location":
                assert not p["value"].endswith(" an") and p["value"] not in {"Warwickshire", "UK, Germany"}


def test_the_news_page_only_gives_facts_about_the_company():
    brine = next(s for s in STARTUPS if s["company"].startswith("Brinecell"))
    news = [p for p in points_for(brine) if p["source_url"].startswith("https://energynews.example.org")]
    assert {(p["field_id"], p["value"]) for p in news} == {("investment", "£2.5 million"), ("founded", "2014"),
                                                         ("employees", "40")}


def test_each_field_gives_at_most_three_points_per_document():
    for startup in STARTUPS:
        for doc in startup["documents"]:
            counts = {}
            for p in X.extract_points(startup["company"], [doc], startup["website"], no_pii):
                counts[p["field_id"]] = counts.get(p["field_id"], 0) + 1
            assert max(counts.values()) <= X.MAX_PER_FIELD


def test_the_real_scrubber_keeps_no_quote_with_personal_data():
    kelvora = STARTUPS[0]
    points = X.extract_points(kelvora["company"], kelvora["documents"], kelvora["website"])   # real scrubber
    assert points
    assert not [p for p in points if X.contains_personal_data(p["quote"])]
