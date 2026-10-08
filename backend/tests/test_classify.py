"""Classifier validate → retry → degrade behavior, with the LLM mocked."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline import classify as clf  # noqa: E402

GOOD = {"department": "Safety", "doc_type": "Circular",
        "date": "2026-05-12", "subject": "psd inspection", "confidence": 0.9}


def test_valid_first_answer_passes_through(monkeypatch):
    monkeypatch.setattr(clf, "chat_json_scored", lambda *a, **k: (dict(GOOD), {}))
    out = clf.classify("some text")
    assert out["department"] == "Safety"
    assert out["confidence"] == 0.9


def test_invalid_then_valid_retries_once(monkeypatch):
    answers = [{"department": "Bogus", "doc_type": "Circular", "date": None},
               dict(GOOD)]
    calls = []

    def fake(prompt, system=None, schema=None):
        calls.append(prompt)
        return answers[len(calls) - 1], {}

    monkeypatch.setattr(clf, "chat_json_scored", fake)
    out = clf.classify("some text")
    assert len(calls) == 2
    assert "invalid" in calls[1]          # retry prompt carries the error
    assert out["department"] == "Safety"  # second answer used


def test_still_invalid_degrades_safely(monkeypatch):
    bad = {"department": "Bogus", "doc_type": "AlsoBogus", "date": "12/05/26"}
    monkeypatch.setattr(clf, "chat_json_scored", lambda *a, **k: (dict(bad), {}))
    out = clf.classify("some text")
    assert out["department"] == "Administration"  # safe default
    assert out["doc_type"] == "Report"
    assert out["date"] is None                    # malformed date dropped
    assert out["confidence"] == 0.0               # flagged for review


def test_llm_exception_degrades_not_raises(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("ollama down")

    monkeypatch.setattr(clf, "chat_json_scored", boom)
    out = clf.classify("some text")
    assert out["department"] == "Administration"
    assert out["confidence"] == 0.0


def test_validate_accepts_null_date():
    assert clf._validate(dict(GOOD, date=None)) is None


def test_validate_rejects_wrong_date_format():
    assert "date" in clf._validate(dict(GOOD, date="12 May 2026"))


def test_schema_constrains_labels_to_the_taxonomy():
    """The schema handed to the model makes a wrong label unrepresentable.

    Backends that support grammar-constrained decoding (Ollama, vLLM) can
    only emit enum members, which is why the retry path above is a fallback
    for backends that ignore the schema rather than the primary defence.
    """
    schema = clf._schema()
    assert schema["properties"]["department"]["enum"] == settings.departments
    assert schema["properties"]["doc_type"]["enum"] == settings.doc_types
    assert set(schema["required"]) >= {"department", "doc_type"}


def test_excerpt_keeps_the_signature_block():
    """Long documents must send head AND tail — the department is often only
    identifiable from the signature block at the very end."""
    body = "middle padding. " * 2000
    doc = "SUBJECT: platform works\n" + body + "\nSigned, Chief Safety Officer"
    excerpt = clf._excerpt(doc)
    assert "SUBJECT: platform works" in excerpt
    assert "Chief Safety Officer" in excerpt
    assert len(excerpt) < len(doc)


def test_short_documents_are_sent_whole():
    doc = "A short circular about lift maintenance."
    assert clf._excerpt(doc) == doc


def test_confidence_comes_from_label_probabilities(monkeypatch):
    # the model's self-rating (0.9) is replaced by P(dept) * P(type)
    monkeypatch.setattr(clf, "chat_json_scored", lambda *a, **k: (
        dict(GOOD), {"department": 0.8, "doc_type": 0.5}))
    assert clf.classify("some text")["confidence"] == 0.4


def test_date_the_document_never_states_is_dropped(monkeypatch):
    monkeypatch.setattr(clf, "chat_json_scored",
                        lambda *a, **k: (dict(GOOD), {}))
    assert clf.classify("Station revenue table, no date")["date"] is None
    assert clf.classify("Circular dated 12 May 2026")["date"] == "2026-05-12"


def test_date_in_text_reads_common_forms():
    f = clf.date_in_text
    assert f("2026-10-02", "Date: 02October 2026")           # OCR run-on
    assert f("2026-03-05", "dated 05/03/2026")
    assert f("2026-12-31", "no later than 31st December, 2026")
    assert f("2026-10-14", "from 14 October to 16 October 2026")
    assert not f("2026-03-05", "dated 15/03/2026")
    assert not f("2026-11-18", "Prepared by Finance, 2026")


def test_letterhead_date_beats_a_body_date(monkeypatch):
    # the model picked the PPE-guideline date from the body
    monkeypatch.setattr(clf, "chat_json_scored", lambda *a, **k: (
        {**GOOD, "date": "2026-06-15"}, {}))
    text = ("## KOCHI METRO RAIL LIMITED\n\nRef: KMRL/SAF/CIR/2026/014\n\n"
            "Date: 15 July 2026\n\nAs per guidelines issued on 15th June 2026.")
    assert clf.classify(text)["date"] == "2026-07-15"


def test_letterhead_date_forms():
    f = clf.letterhead_date
    assert f("Ref: X\nDate: 05 August 2026\n") == "2026-08-05"
    assert f("**Dated:** 5th Aug, 2026") == "2026-08-05"
    assert f("Date of Issue: 05/08/2026") == "2026-08-05"
    assert f("| Date: 2026-01-08 |") == "2026-01-08"
    assert f("Date: 31st September 2026") is None          # not a real day
    assert f("The update date is unknown") is None
    assert f("x" * 2000 + "\nDate: 05 August 2026") is None  # not the letterhead
