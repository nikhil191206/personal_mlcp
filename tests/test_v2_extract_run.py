"""tools/v2_extract_run.py: prints data points and saves trimmed page texts as test fixtures (no network here)."""
import json

from atlas.v2 import extract as X
from tests.fixtures import v2_pages
from tools import v2_extract_run as T


def test_run_prints_points_and_saves_fixtures_that_extract_the_same(monkeypatch, tmp_path, capsys):
    kelvora = v2_pages.load_startups()[0]
    monkeypatch.setattr(T, "collect_documents", lambda company, website, only: (None, kelvora["documents"]))
    monkeypatch.setattr(T, "FIXTURES", tmp_path)
    assert T.main([kelvora["company"], "--website", kelvora["website"], "--website-only", "--save-fixtures"]) == 0
    out = capsys.readouterr().out
    assert "fields filled" in out and "Eindhoven, the Netherlands" in out and "not found:" in out
    assert "startups.json" in out and "https://www.kelvora.example/about" in out

    saved = sorted(tmp_path.glob("real_*.txt"))
    assert len(saved) == 2
    first = saved[0].read_text(encoding="utf-8").splitlines()
    assert first[0].startswith("URL: https://www.kelvora.example") and first[1].startswith("SAVED PAGE TEXT:")

    monkeypatch.setattr(v2_pages, "PAGES", tmp_path)
    docs = [v2_pages.load_doc(p.name) for p in saved]
    again = X.extract_points(kelvora["company"], docs, kelvora["website"])               # real scrubber both times
    before = X.extract_points(kelvora["company"], kelvora["documents"], kelvora["website"])
    key = lambda pts: {(p["field_id"], p["value"]) for p in pts}   # noqa: E731
    assert key(before) <= key(again)


def test_saved_text_drops_sentences_with_personal_data(monkeypatch):
    doc = type("D", (), {"url": "https://a.example/x", "text": "One. Two. Three. Contact Jane Doe at jane.doe@example.com. "
                                                           "Acme was founded in 2016."})()
    points = X.extract_points("Acme", [doc], "https://a.example", lambda q: False)
    text = T.trimmed_text("Acme", doc, points, "https://a.example")
    assert "jane.doe@example.com" not in text and "Acme was founded in 2016." in text


def test_slug_and_fixture_names_are_safe():
    assert T.slug("Hyperloop TT / Ltd.") == "hyperloop_tt_ltd"
    assert T.slug("???") == "page"
