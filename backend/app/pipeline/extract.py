"""Structured entity extraction + language detection for one document.

Pulls the fields office staff actually chase — reference numbers, dates,
deadlines, amounts, who it's addressed to — into queryable JSON. Runs as one
extra local-LLM pass during processing. Language detection is pure unicode
arithmetic (Malayalam block U+0D00–U+0D7F): free, and it makes the bilingual
reality of a Kerala archive visible in the UI even before a multilingual
embedder is switched on.
"""
import re

from app.pipeline.llm import chat_json

# KMRL/OPS/CIR/2026/063, KMRL-SAF-CIR-2026-014, TND-PRC-09/2026 ...
_REF = re.compile(r"\b[A-Z][A-Z0-9]{1,9}(?:[/-][A-Z0-9]{1,10}){2,6}\b")

_SYSTEM = (
    "You extract structured metadata from internal KMRL documents. "
    "Reply with ONLY a JSON object with these keys:\n"
    '  "reference_numbers": list of document/file reference codes\n'
    '  "dates": list of dates mentioned, ISO YYYY-MM-DD where possible\n'
    '  "deadlines": list of {"date": ISO date or null, "what": short phrase}'
    " for anything that must happen by a date (submissions, compliance, "
    "payments, inspections)\n"
    '  "amounts": list of monetary amounts as written (with currency)\n'
    '  "addressed_to": list of roles/departments/people the document is '
    "directed at\n"
    "Use [] when nothing fits. Never invent values."
)

_EMPTY = {"reference_numbers": [], "dates": [], "deadlines": [],
          "amounts": [], "addressed_to": []}


def clean_entities(raw: dict) -> dict:
    """Validate/truncate a raw entity dict into the canonical shape.

    Shared by the standalone extractor below and by the combined
    summarize-and-extract call in summarize.py.
    """
    out = dict(_EMPTY)
    if not isinstance(raw, dict):
        return out
    for key in out:
        val = raw.get(key)
        if isinstance(val, list):
            if key == "deadlines":
                out[key] = [
                    {"date": d.get("date"), "what": str(d.get("what", ""))[:120]}
                    for d in val if isinstance(d, dict) and d.get("what")
                ][:10]
            else:
                out[key] = [str(v)[:80] for v in val if v][:10]
    # "Rs crore" with no figure is a unit, not an amount
    out["amounts"] = [a for a in out["amounts"]
                      if any(ch.isdigit() for ch in a)]
    return out


_ISSUER = r"(?:issued by|sd/-|signed by|from:|approved by)\s*[:,-]?\s*(?:the\s+)?"


def ground(entities: dict | None, markdown: str) -> dict | None:
    """Drop extracted values the document itself doesn't support.

    * dates the text never states — "April and May" came back as
      2025-04-01 and 2025-05-01;
    * "addressed to" entries that are really the issuer/signatory — the
      model listed "General Manager (Operations)" for a notice *issued by*
      that officer, despite being told not to.
    """
    if not entities:
        return entities
    from app.pipeline.classify import date_in_text

    out = dict(entities)
    out["dates"] = [d for d in out.get("dates") or []
                    if date_in_text(str(d), markdown)]
    low = markdown.lower()
    out["addressed_to"] = [
        a for a in out.get("addressed_to") or []
        if not re.search(_ISSUER + re.escape(a.lower()), low)]
    return out


def harvest_refs(text: str, limit: int = 10) -> list[str]:
    """Reference codes found anywhere in the text, by pattern — free, and it
    covers the parts of a long document the model never read."""
    seen: dict[str, None] = {}
    for m in _REF.finditer(text):
        ref = m.group(0)
        if any(ch.isdigit() for ch in ref):
            seen.setdefault(ref, None)
        if len(seen) >= limit:
            break
    return list(seen)


def extract_entities(markdown: str) -> dict:
    """LLM pass -> validated entity dict (never raises, degrades to empty)."""
    text = markdown[:6000]
    try:
        raw = chat_json(f"Document:\n\n{text}\n\nExtract the metadata JSON.",
                        system=_SYSTEM)
    except Exception:
        return dict(_EMPTY)
    return clean_entities(raw)


def detect_language(text: str) -> str:
    """'en', 'ml', or 'ml+en' from Malayalam-script character ratio."""
    sample = text[:4000]
    letters = [c for c in sample if c.isalpha()]
    if not letters:
        return "en"
    ml = sum(1 for c in letters if "ഀ" <= c <= "ൿ")
    ratio = ml / len(letters)
    if ratio > 0.6:
        return "ml"
    if ratio > 0.05:
        return "ml+en"
    return "en"
