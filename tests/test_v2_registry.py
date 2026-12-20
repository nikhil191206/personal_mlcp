from atlas.v2.registry import Registry, family
from atlas.v2.store import MemoryBackend


def make(refused=()):
    return Registry(MemoryBackend(), refused=lambda: set(refused))


def test_family_ignores_subdomains():
    assert family("https://www.news.example.com/a") == "example.com"
    assert family("https://x.example.co.uk/a") == "example.co.uk"


def test_confirm_trusts_and_reject_blocks_the_whole_family():
    r = make()
    assert r.status("https://news.example.com/a") == "new"
    assert r.confirm("https://news.example.com/a") == "trusted"
    assert r.status("https://other.example.com/b") == "trusted"
    assert r.reject("https://example.com") == "blocked"
    assert r.status("https://news.example.com/a") == "blocked"


def test_version_1_refused_site_stays_blocked_whatever_anyone_clicks():
    r = make(refused=["blocked.com"])
    assert r.status("https://www.blocked.com/page") == "blocked"
    assert r.confirm("https://www.blocked.com/page") == "blocked"


def test_registry_is_saved_and_reloaded():
    backend = MemoryBackend()
    Registry(backend, refused=lambda: set()).confirm("https://good.org/x")
    assert Registry(backend, refused=lambda: set()).snapshot()["trusted"] == ["good.org"]
