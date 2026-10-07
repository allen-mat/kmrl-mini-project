"""Summarize a document into a short abstract + key points.

Short docs are summarized in one pass. Long docs get a map-reduce pass:
each section is summarized first, then the section summaries are combined —
so page 40 of a long report still influences the final abstract.

`summarize_and_extract` is the ingestion entry point: it folds entity
extraction into the same LLM call as the summary, cutting one full local
generation per document.
"""
from app import activity
from app.pipeline import extract
from app.pipeline.llm import chat, chat_json

log = activity.get_logger("summarize")

_SYSTEM = (
    "You summarize internal documents for Kochi Metro Rail Limited staff. "
    "Be factual and concise. Never invent details not present in the text."
)

_COMBINED_SYSTEM = (
    "You summarize internal documents for Kochi Metro Rail Limited staff and "
    "extract their key metadata. Be factual and concise; never invent "
    "details not present in the text. Reply with ONLY a JSON object with "
    "these keys:\n"
    '  "summary": 2-3 sentence factual summary\n'
    '  "key_points": list of 3-5 short strings\n'
    '  "entities": object with keys:\n'
    '     "reference_numbers": list of document/file reference codes\n'
    '     "dates": list of dates mentioned, ISO YYYY-MM-DD where possible\n'
    '     "deadlines": list of {"date": ISO date or null, "what": short '
    "phrase} for anything that must happen by a date\n"
    '     "amounts": list of monetary amounts as written (with currency)\n'
    '     "addressed_to": list of roles/departments/people addressed\n'
    "Use [] when nothing fits."
)

# One-pass threshold. Below this the whole doc fits comfortably in context.
_SINGLE_PASS_CHARS = 8000
# Size of each map-step section for long documents.
_SECTION_CHARS = 6000


def summarize(markdown: str) -> dict:
    """Return {summary, key_points}."""
    if len(markdown) <= _SINGLE_PASS_CHARS:
        return _summarize_pass(markdown)

    # ---- map: summarize each section independently ----
    sections = [markdown[i: i + _SECTION_CHARS]
                for i in range(0, len(markdown), _SECTION_CHARS)]
    partials = []
    for i, section in enumerate(sections):
        text = chat(
            f"Summarize this section ({i + 1}/{len(sections)}) of a longer "
            "document in 2-3 sentences. Keep concrete facts (dates, ids, "
            f"amounts).\n\n'''\n{section}\n'''",
            system=_SYSTEM, temperature=0.2,
        )
        partials.append(text.strip())

    # ---- reduce: combine the section summaries ----
    combined = "\n\n".join(
        f"Section {i + 1}: {p}" for i, p in enumerate(partials)
    )
    return _summarize_pass(combined,
                           note="The text below is section summaries of one "
                                "document; write a summary of the WHOLE "
                                "document from them.")


def summarize_and_extract(markdown: str) -> tuple[dict, dict]:
    """Summary + key points + entities in ONE local-LLM call.

    Returns ({summary, key_points}, entities). This replaced two sequential
    generations (summarize, then extract) during ingestion — on a 7B local
    model that's a large slice of per-document processing time. Long docs
    still map-reduce their sections; the reduce call carries the document
    head so entities come from real text, not from summaries.
    """
    if len(markdown) <= _SINGLE_PASS_CHARS:
        return _combined_pass(markdown)

    # ---- map: summarize each section independently (unchanged) ----
    sections = [markdown[i: i + _SECTION_CHARS]
                for i in range(0, len(markdown), _SECTION_CHARS)]
    log.info("Long document (%s chars): summarising %d sections first",
             f"{len(markdown):,}", len(sections))
    partials = []
    for i, section in enumerate(sections):
        log.info("Section %d/%d", i + 1, len(sections))
        text = chat(
            f"Summarize this section ({i + 1}/{len(sections)}) of a longer "
            "document in 2-3 sentences. Keep concrete facts (dates, ids, "
            f"amounts).\n\n'''\n{section}\n'''",
            system=_SYSTEM, temperature=0.2,
        )
        partials.append(text.strip())

    combined = "\n\n".join(
        f"Section {i + 1}: {p}" for i, p in enumerate(partials)
    )
    return _combined_pass(
        combined, head=markdown[:6000],
        note="The text below is section summaries of one document; write the "
             "summary and key points for the WHOLE document from them.")


def _combined_pass(text: str, head: str | None = None,
                   note: str = "") -> tuple[dict, dict]:
    """One JSON call -> ({summary, key_points}, entities).

    `head` (long docs only) is original document text for entity extraction,
    since `text` is then section summaries. Falls back to the original
    two-call path if the model's JSON is unusable, so a flaky reply degrades
    to slower, never to broken.
    """
    prompt = (
        (note + "\n\n" if note else "")
        + f"Text:\n'''\n{text[:_SINGLE_PASS_CHARS]}\n'''\n\n"
        + ("Extract the entities from this excerpt of the original "
           f"document:\n'''\n{head}\n'''\n\n" if head else "")
        + "Return the JSON object."
    )
    try:
        raw = chat_json(prompt, system=_COMBINED_SYSTEM)
        summary = str(raw.get("summary") or "").strip()
        points = [str(p).strip() for p in (raw.get("key_points") or [])
                  if str(p).strip()][:8]
        if summary:
            return ({"summary": summary, "key_points": points},
                    extract.clean_entities(raw.get("entities") or {}))
    except Exception as e:
        log.warning("Combined summary reply unusable (%s) — falling back to "
                    "two separate calls", e)

    return (_summarize_pass(text, note=note),
            extract.extract_entities(head or text))


def _summarize_pass(text: str, note: str = "") -> dict:
    prompt = (
        (note + "\n\n" if note else "")
        + "Summarize the following in 2-3 sentences, then list 3-5 key "
          "points as bullet lines starting with '- '.\n\n"
        + f"'''\n{text[:_SINGLE_PASS_CHARS]}\n'''"
    )
    out = chat(prompt, system=_SYSTEM, temperature=0.3)

    # Split the prose summary from the bullet list.
    lines = out.splitlines()
    bullets = [l.strip()[2:].strip() for l in lines
               if l.strip().startswith("- ")]
    summary = " ".join(
        l.strip() for l in lines if l.strip() and not l.strip().startswith("- ")
    )
    return {"summary": summary, "key_points": bullets}
