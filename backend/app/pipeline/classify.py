"""Classify a document: department, doc-type, date, subject.

This is the part of the project we later FINE-TUNE (LoRA). Today it runs on the
base local model via few-shot prompting; once we have a labeled KMRL dataset,
the same `classify()` interface stays — only the underlying model changes.

LLM-call pattern used across the project: validate the reply, retry once with
the error appended, then degrade gracefully — never crash the pipeline on a
malformed model response.
"""
import json
import re

from app.config import settings
from app.pipeline.llm import chat_json

_SYSTEM = (
    "You are a document classifier for Kochi Metro Rail Limited (KMRL). "
    "Given a document's text, return STRICT JSON with these keys: "
    "department, doc_type, date (YYYY-MM-DD or null), subject (short slug, "
    "<=6 words), confidence (0-1). Choose department and doc_type ONLY from the "
    "provided allowed lists."
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Excerpt budget, split head/tail. The head carries the letterhead, subject
# line and addressee; the TAIL carries the signature block — "Chief Safety
# Officer", "for Finance Dept" — which is often the only unambiguous
# department signal in a letter whose body is about something else. Sending
# head-only threw that away on every long document.
_HEAD_CHARS = 3000
_TAIL_CHARS = 1000


def _schema() -> dict:
    """JSON schema that makes an out-of-taxonomy label unrepresentable.

    Ollama and vLLM both constrain decoding to this grammar, so `department`
    and `doc_type` come back inside the allowed lists by construction rather
    than by validation-and-retry. The retry path below still exists for
    backends that ignore the schema (MLX).
    """
    return {
        "type": "object",
        "properties": {
            "department": {"type": "string", "enum": settings.departments},
            "doc_type": {"type": "string", "enum": settings.doc_types},
            "date": {"type": ["string", "null"]},
            "subject": {"type": "string"},
            "confidence": {"type": "number"},
        },
        "required": ["department", "doc_type", "date", "subject",
                     "confidence"],
    }


def _excerpt(markdown: str) -> str:
    if len(markdown) <= _HEAD_CHARS + _TAIL_CHARS:
        return markdown
    return (markdown[:_HEAD_CHARS]
            + "\n\n[... middle of document omitted ...]\n\n"
            + markdown[-_TAIL_CHARS:])


def _build_prompt(markdown: str, correction: str = "") -> str:
    excerpt = _excerpt(markdown)
    return (
        f"Allowed departments: {settings.departments}\n"
        f"Allowed doc_types: {settings.doc_types}\n\n"
        f"Document text:\n'''\n{excerpt}\n'''\n\n"
        + (f"Your previous answer was invalid: {correction}. Fix it.\n"
           if correction else "")
        + "Return only the JSON object."
    )


def _validate(result: dict) -> str | None:
    """Return a description of what's wrong, or None if valid."""
    if not isinstance(result, dict):
        return "not a JSON object"
    problems = []
    if result.get("department") not in settings.departments:
        problems.append(f"department {result.get('department')!r} not in "
                        "the allowed list")
    if result.get("doc_type") not in settings.doc_types:
        problems.append(f"doc_type {result.get('doc_type')!r} not in "
                        "the allowed list")
    date = result.get("date")
    if date is not None and not (isinstance(date, str) and _DATE_RE.match(date)):
        problems.append(f"date {date!r} is not YYYY-MM-DD or null")
    return "; ".join(problems) or None


def sees_whole_document(markdown: str) -> bool:
    """True when the classifier's excerpt is the entire document."""
    return len(markdown) <= _HEAD_CHARS + _TAIL_CHARS


def classify(markdown: str, trace: dict | None = None) -> dict:
    """Return {department, doc_type, date, subject, confidence}.

    Validate → retry once with the error → degrade to safe defaults.

    `trace`, if given, receives the exact conversation of the accepted
    attempt ("messages" + the model's "reply"). The summarizer continues
    that conversation so the server's prompt cache already holds the
    document — see summarize.summarize_and_extract.
    """
    correction = ""
    result: dict = {}
    for _attempt in range(2):
        prompt = _build_prompt(markdown, correction)
        try:
            result = chat_json(prompt, system=_SYSTEM, schema=_schema())
        except Exception as e:  # LLM down / unparseable — try once more
            correction = f"unparseable response ({e})"
            result = {}
            continue
        error = _validate(result)
        if error is None:
            if trace is not None:
                trace["messages"] = [{"role": "system", "content": _SYSTEM},
                                     {"role": "user", "content": prompt}]
                trace["reply"] = json.dumps(result, ensure_ascii=False)
            break
        correction = error
    else:
        # Still invalid after the retry: keep whatever fields ARE valid,
        # degrade the rest. `confidence: 0` marks it for human review.
        result = {k: v for k, v in (result or {}).items()
                  if k in {"department", "doc_type", "date", "subject"}}
        result["confidence"] = 0.0
        if result.get("department") not in settings.departments:
            result["department"] = "Administration"
        if result.get("doc_type") not in settings.doc_types:
            result["doc_type"] = "Report"
        date = result.get("date")
        if not (isinstance(date, str) and _DATE_RE.match(date)):
            result["date"] = None

    # Defensive normalization so downstream (naming/sorting) is always safe.
    result.setdefault("department", "Administration")
    result.setdefault("doc_type", "Report")
    result.setdefault("date", None)
    result.setdefault("subject", "untitled")
    result.setdefault("confidence", 0.0)
    return result
