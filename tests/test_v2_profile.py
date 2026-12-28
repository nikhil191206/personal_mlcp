import pytest

from atlas.v2.profile import Profile, load_profile


def test_the_shipped_profile_file_loads_with_the_expected_defaults():
    p = load_profile()
    assert p.mode("CP1") == p.mode("CP2") == p.mode("CP3") == "on"
    assert p.mode("CP4") == "on" and p.max_reruns == 3 and p.reminder_hours == 12
    assert p.channels["search"] is False


def test_yaml_style_booleans_and_missing_file(tmp_path):
    f = tmp_path / "p.yaml"; f.write_text("checkpoints:\n  CP1: on\n  CP2: off\n  CP3: auto\n", encoding="utf-8")
    p = load_profile(str(f))
    assert [p.mode(c) for c in ("CP1", "CP2", "CP3")] == ["on", "off", "auto"]
    assert load_profile(str(tmp_path / "missing.yaml")).mode("CP2") == "on"


def test_cp4_cannot_be_switched_off_and_bad_values_are_refused():
    assert Profile(checkpoints={"CP4": "off"}).mode("CP4") == "on"
    with pytest.raises(ValueError):
        Profile(checkpoints={"CP1": "maybe"})
    with pytest.raises(ValueError):
        Profile(auto_confidence="low")


def test_the_profile_file_limits_and_trade_feed_switch_are_used(tmp_path):
    """Parth's gaps: trade_rss_feeds switches the stored items, and the search / page limits come from the file."""
    f = tmp_path / "p.yaml"
    f.write_text("schema_version: '1.0'\nchannels:\n  trade_rss_feeds: {enabled: false}\n  company_website: {enabled: true}\n"
                 "search:\n  max_results_per_search_call: 7\n  max_documents_per_job: 12\n  max_pages_per_domain: 3\n", encoding="utf-8")
    p = load_profile(str(f))
    assert p.channels["stored_items"] is False and p.channels["own_site"] is True
    assert (p.search_results_per_call, p.max_documents, p.max_pages_per_domain) == (7, 12, 3)
    shipped = load_profile()
    assert shipped.max_documents == 25 and shipped.max_pages_per_domain == 4 and shipped.search_results_per_call == 10
