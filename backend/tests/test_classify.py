"""Classifier validate → retry → degrade behavior, with the LLM mocked."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline import classify as clf  # noqa: E402

GOOD = {"department": "Safety", "doc_type": "Circular",
        "date": "2026-05-12", "subject": "psd inspection", "confidence": 0.9}


def test_valid_first_answer_passes_through(monkeypatch):
    monkeypatch.setattr(clf, "chat_json", lambda *a, **k: dict(GOOD))
    out = clf.classify("some text")
    assert out["department"] == "Safety"
    assert out["confidence"] == 0.9


def test_invalid_then_valid_retries_once(monkeypatch):
    answers = [{"department": "Bogus", "doc_type": "Circular", "date": None},
               dict(GOOD)]
    calls = []

    def fake(prompt, system=None, schema=None):
        calls.append(prompt)
        return answers[len(calls) - 1]

    monkeypatch.setattr(clf, "chat_json", fake)
    out = clf.classify("some text")
    assert len(calls) == 2
    assert "invalid" in calls[1]          # retry prompt carries the error
    assert out["department"] == "Safety"  # second answer used


def test_still_invalid_degrades_safely(monkeypatch):
    bad = {"department": "Bogus", "doc_type": "AlsoBogus", "date": "12/05/26"}
    monkeypatch.setattr(clf, "chat_json", lambda *a, **k: dict(bad))
    out = clf.classify("some text")
    assert out["department"] == "Administration"  # safe default
    assert out["doc_type"] == "Report"
    assert out["date"] is None                    # malformed date dropped
    assert out["confidence"] == 0.0               # flagged for review


def test_llm_exception_degrades_not_raises(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("ollama down")

    monkeypatch.setattr(clf, "chat_json", boom)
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
