"""Deadlines -> calendars: RFC 5545 output, feed keys, endpoints."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import calendar, store  # noqa: E402

ENTS = {"deadlines": [{"date": "2999-11-01", "what": "Retention change; takes effect, all stations"},
                      {"date": None, "what": "undated"},
                      {"date": "2000-01-01", "what": "long past"}]}


@pytest.fixture()
def archive(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
    store.save_document("d1", "circular.pdf", {"department": "Safety",
                        "doc_type": "Circular", "date": None, "subject": "x",
                        "confidence": 1.0}, {"summary": "s", "key_points": []},
                        "text", 1, entities=ENTS)


def test_deadlines_scope_and_index(archive):
    allx = calendar.deadlines()
    assert [(d["date"], d["n"]) for d in allx] == [("2000-01-01", 2), ("2999-11-01", 0)]
    assert [d["n"] for d in calendar.deadlines("upcoming")] == [0]
    assert calendar.one("d1", 0)["what"].startswith("Retention")
    assert calendar.one("d1", 1) is None           # undated: no event


def test_ics_is_rfc5545_shaped(archive):
    body = calendar.ics(calendar.deadlines(), feed=True)
    lines = body.split("\r\n")
    assert body.endswith("\r\n") and "\n" not in body.replace("\r\n", "")
    assert all(len(l.encode()) <= 75 for l in lines)
    assert body.count("BEGIN:VEVENT") == 2 and body.count("DTSTAMP:") == 2
    assert "DTSTART;VALUE=DATE:29991101" in body
    assert "DTEND;VALUE=DATE:29991102" in body            # exclusive end
    assert "Retention change\; takes effect\\, all stations" in body
    assert "TRIGGER:-P1D" in body and "REFRESH-INTERVAL" in body


def test_folding_never_splits_a_malayalam_character():
    line = "SUMMARY:" + "ഓണം മെട്രോ " * 20
    folded = calendar._fold(line)
    for part in folded.split("\r\n"):
        assert len(part.encode()) <= 75
        part.encode().decode()                 # whole characters only
    assert folded.replace("\r\n ", "") == line


def test_feed_key_round_trip(monkeypatch, tmp_path):
    from app import auth
    from app.config import settings

    monkeypatch.setattr(settings, "chroma_dir", str(tmp_path / "chroma"))
    with auth._conn():
        pass                                    # seeds the demo users
    key = calendar.feed_key("officer")
    assert calendar.user_for_key(key) == "officer"
    forged = key[:-1] + ("1" if key[-1] == "0" else "0")
    assert calendar.user_for_key(forged) is None
    assert calendar.user_for_key("nobody." + key.split(".")[1]) is None
