"""Classify a document: department, doc-type, date, subject.

This is the part of the project we later FINE-TUNE (LoRA). Today it runs on the
base local model via few-shot prompting; once we have a labeled KMRL dataset,
the same `classify()` interface stays — only the underlying model changes.
"""
from app.config import settings
from app.pipeline.llm import chat_json

_SYSTEM = (
    "You are a document classifier for Kochi Metro Rail Limited (KMRL). "
    "Given a document's text, return STRICT JSON with these keys: "
    "department, doc_type, date (YYYY-MM-DD or null), subject (short slug, "
    "<=6 words), confidence (0-1). Choose department and doc_type ONLY from the "
    "provided allowed lists."
)


def classify(markdown: str) -> dict:
    """Return {department, doc_type, date, subject, confidence}."""
    excerpt = markdown[:4000]  # head of the doc is usually enough to classify
    prompt = (
        f"Allowed departments: {settings.departments}\n"
        f"Allowed doc_types: {settings.doc_types}\n\n"
        f"Document text:\n'''\n{excerpt}\n'''\n\n"
        "Return only the JSON object."
    )
    result = chat_json(prompt, system=_SYSTEM)

    # Defensive normalization so downstream (naming/sorting) is always safe.
    result.setdefault("department", "Administration")
    result.setdefault("doc_type", "Report")
    result.setdefault("date", None)
    result.setdefault("subject", "untitled")
    result.setdefault("confidence", 0.0)
    return result
