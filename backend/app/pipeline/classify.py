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
from app.pipeline.llm import chat_json_scored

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


_MONTHS = ["january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"]


def _norm_dates(text: str) -> str:
    t = text.lower()
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", t)        # 2nd -> 2
    t = re.sub(r"(\d)([a-z])", r"\1 \2", t)              # OCR: 02october
    t = re.sub(r"([a-z])(\d)", r"\1 \2", t)
    return re.sub(r"[\s,]+", " ", t)


def date_in_text(iso: str, text: str) -> bool:
    """Whether the document actually states this date, in any common form."""
    m = _DATE_RE.match(iso or "")
    if not m:
        return False
    y, mo, d = (int(x) for x in iso.split("-"))
    if not 1 <= mo <= 12:
        return False
    full, short = _MONTHS[mo - 1], _MONTHS[mo - 1][:3]
    t = _norm_dates(text)
    forms = [iso]
    for dd in {f"{d}", f"{d:02d}"}:
        for mm in {f"{mo}", f"{mo:02d}"}:
            for yy in (f"{y}", f"{y % 100:02d}"):
                forms += [f"{dd}/{mm}/{yy}", f"{dd}-{mm}-{yy}",
                          f"{dd}.{mm}.{yy}"]
        forms += [f"{dd} {full} {y}", f"{dd} {short} {y}",
                  f"{full} {dd} {y}", f"{short} {dd} {y}",
                  f"{dd} {short}. {y}"]
        # "15-Oct-2026", "15/Oct/2026", "15.Oct.2026" — common on invoices
        for sep in "-/.":
            forms += [f"{dd}{sep}{short}{sep}{y}", f"{dd}{sep}{full}{sep}{y}"]
        if str(y) in t:     # "from 14 October to 16 October 2026"
            forms += [f"{dd} {full}", f"{full} {dd}"]
    if any(re.search(r"(?<!\d)" + re.escape(f) + r"(?!\d)", t)
           for f in forms):
        return True
    # first day of a range: "from 4 to 7 September 2026", "4-7 Sept"
    return str(y) in t and bool(re.search(
        r"(?<!\d)0?%d\s*(?:to|-|–|and|&)\s*\d{1,2}\s+(?:%s|%s)"
        % (d, full, short), t))


# "Date: 05 August 2026", "**Dated:** 5th Aug, 2026", "Date of Issue: 05/08/2026"
_LETTERHEAD_DATE = re.compile(
    r"^[\s>#*_|-]*(?:date of issue|dated|date)[\s*_]*[:.\-–][\s*_]*"
    r"([0-9]{1,2}(?:st|nd|rd|th)?[\s.,/-]+[A-Za-z]{3,9}\.?[\s.,/-]+\d{4}"
    r"|\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4})",
    re.IGNORECASE | re.MULTILINE)


def _parse_date(s: str) -> str | None:
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s.strip(), flags=re.I)
    if _DATE_RE.match(s):
        y, mo, d = (int(x) for x in s.split("-"))
    elif m := re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s):
        d, mo, y = (int(x) for x in m.groups())       # Indian DD/MM/YYYY
    elif m := re.fullmatch(r"(\d{1,2})[\s.,/-]+([A-Za-z]{3,9})\.?[\s.,/-]+(\d{4})",
                           s):
        name = m.group(2).lower()
        months = [i for i, full in enumerate(_MONTHS, 1)
                  if full.startswith(name)]
        if not months:
            return None
        d, mo, y = int(m.group(1)), months[0], int(m.group(3))
    else:
        return None
    try:
        import datetime
        return datetime.date(y, mo, d).isoformat()
    except ValueError:              # "31st September" — not a real date
        return None


def letterhead_date(markdown: str) -> str | None:
    """The issue date printed in the letterhead ("Date: 05 August 2026").

    Office documents state their own date on a labelled line near the top.
    When that line exists it IS the document date — more reliable than the
    model, which sometimes picks a body date ("guidelines issued on 15th
    June") or a deadline instead.
    """
    m = _LETTERHEAD_DATE.search(markdown[:1500])
    return _parse_date(m.group(1)) if m else None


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
            result, scores = chat_json_scored(prompt, _SYSTEM, _schema())
        except Exception as e:  # LLM down / unparseable — try once more
            correction = f"unparseable response ({e})"
            result = {}
            continue
        error = _validate(result)
        if error is None:
            # The trace keeps the model's exact reply (prompt-cache match);
            # the confidence and date fixes below apply to the result only.
            if trace is not None:
                trace["messages"] = [{"role": "system", "content": _SYSTEM},
                                     {"role": "user", "content": prompt}]
                trace["reply"] = json.dumps(result, ensure_ascii=False)
            if scores:
                result = {**result, "confidence": round(
                    scores.get("department", 1.0)
                    * scores.get("doc_type", 1.0), 2)}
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

    if result.get("date") and not date_in_text(result["date"], markdown):
        # the model filled the slot with a date the document never states
        # (an XLSX with no date at all came back "2026-11-18")
        result["date"] = None
    printed = letterhead_date(markdown)
    if printed:
        result["date"] = printed

    # Defensive normalization so downstream (naming/sorting) is always safe.
    result.setdefault("department", "Administration")
    result.setdefault("doc_type", "Report")
    result.setdefault("date", None)
    result.setdefault("subject", "untitled")
    result.setdefault("confidence", 0.0)
    return result
