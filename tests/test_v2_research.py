from types import SimpleNamespace as NS

from atlas.v2.models import Job
from atlas.v2.profile import Profile
from atlas.v2.registry import Registry
from atlas.v2.research import collect
from atlas.v2.store import MemoryBackend


def fake_scout(job, profile):
    item = NS(source_url="https://trade.com/a", title="ABC launches pump", source_id="trade", published_at="2026-11-01",
              collected_at="2026-12-01T00:00:00Z")
    bad = NS(source_url="https://blocked.com/x", title="Blocked story", source_id="b", published_at=None, collected_at="2026-12-01T00:00:00Z")
    filing = NS(url="https://www.sec.gov/f1", title="8-K", date="2026-10-01")
    mention = NS(url="https://news.com/m", title="ABC in the news", date="2026-12-02")
    return {"items": [item, bad, item], "filings": [filing], "mentions": [mention], "website": "https://abc.com",
            "refused_hosts": set()}


def reg():
    r = Registry(MemoryBackend(), refused=lambda: set())
    r.reject("https://blocked.com")
    return r


def test_collect_builds_documents_without_duplicates_or_blocked_sites():
    docs = collect(Job(company="ABC"), scout=fake_scout, registry=reg(), profile=Profile())
    urls = [d.url for d in docs]
    assert urls == ["https://trade.com/a", "https://www.sec.gov/f1", "https://news.com/m", "https://abc.com"]
    assert {d.channel for d in docs} == {"trade", "sec_edgar", "news_mentions", "own_site"}
    assert all(d.text == "" for d in docs)  # no page text


def test_channels_can_be_switched_off():
    p = Profile(channels={"stored_items": False, "sec_edgar": True, "news_mentions": False, "own_site": False, "search": False})
    docs = collect(Job(company="ABC"), scout=fake_scout, registry=reg(), profile=p)
    assert [d.channel for d in docs] == ["sec_edgar"]


def test_search_is_used_only_when_switched_on():
    calls = []
    def search(job, profile, refused):
        calls.append(1)
        from atlas.v2.research import _doc
        return [_doc("https://found.org/z", "Found", "search")]
    off = collect(Job(company="ABC"), scout=fake_scout, registry=reg(), profile=Profile(), search=search)
    assert not calls and all(d.channel != "search" for d in off)
    p = Profile(channels={"stored_items": False, "sec_edgar": False, "news_mentions": False, "own_site": False, "search": True})
    on = collect(Job(company="ABC"), scout=fake_scout, registry=reg(), profile=p, search=search)
    assert calls and [d.url for d in on] == ["https://found.org/z"]


def test_a_channel_that_gave_nothing_is_explained():
    from atlas.v2.models import Document, Job
    from atlas.v2.research import _empty_channels
    job = Job(company="A")
    ch = {"sec_edgar": True, "own_site": True, "news_mentions": False, "stored_items": False, "search": False}
    notes = _empty_channels(job, ch, [Document(doc_id="x", url="https://sec.gov/f", channel="sec_edgar")], {})
    assert notes == ["The company website was not listed: no website address was given and none was found."]
    both = _empty_channels(job, ch, [], {"website": "https://a.example.com"})
    assert both[0] == "No pages came from SEC filings." and "does not allow this website" in both[1]
