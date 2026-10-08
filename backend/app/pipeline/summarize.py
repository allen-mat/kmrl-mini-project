"""Summarize a document into a short abstract + key points.

Short docs are summarized in one pass. Long docs get a map-reduce pass:
each section is summarized first, then the section summaries are combined —
so page 40 of a long report still influences the final abstract.

`summarize_and_extract` is the ingestion entry point: it folds entity
extraction into the same LLM call as the summary, cutting one full local
generation per document.
"""
import re
import time

from app import activity
from app.config import settings
from app.pipeline import classify, extract
from app.pipeline.llm import chat, chat_json, chat_messages, parse_json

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
    '  "summary": 2-3 sentences that state the document\'s main decision, '
    "change, finding or figure WITH its concrete values (numbers, amounts, "
    "names, dates) — e.g. \"retention raised from 30 to 45 days from 1 Nov "
    "2026\", not \"updates the retention period\". For a table, name the "
    "top and bottom rows and their values.\n"
    '  "key_points": list of 3-5 strings of at most 20 words, each with a '
    "concrete fact\n"
    '  "issued_on": the date the document itself was issued, signed or '
    "dated, ISO YYYY-MM-DD, or null if it states none. NOT a deadline, "
    "effective date or the period it covers.\n"
    '  "entities": object with keys:\n'
    '     "reference_numbers": list of document/file reference codes\n'
    '     "dates": up to 6 key dates mentioned, ISO YYYY-MM-DD\n'
    '     "deadlines": list of {"date": ISO date or null, "what": short '
    "phrase} for things that must be done, or that come into force, by a "
    "date (submissions, payments, repairs, deliveries, inspections, a rule "
    "taking effect) — not the end date of an event or a period\n"
    '     "amounts": list of monetary amounts exactly as written, each with '
    "its number and currency (\"Rs. 2.4 crore\"); skip a bare unit\n"
    '     "addressed_to": up to 4 roles/departments/people the document is '
    "directed at — not its author or signatory\n"
    "Use [] when nothing fits."
)

# Asked as a follow-up turn in the classifier's conversation (see
# summarize_and_extract). Same output contract as _COMBINED_SYSTEM.
_FOLLOWUP = (
    "Now, for the same document, write a summary for KMRL staff and extract "
    "its key metadata. Be factual and concise; never invent details not in "
    "the text. Reply with ONLY a JSON object with these keys:\n"
    + _COMBINED_SYSTEM.split("these keys:\n", 1)[1]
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


def summarize_and_extract(markdown: str, followup: dict | None = None,
                          doc_id: str | None = None) -> tuple[dict, dict]:
    """Summary + key points + entities in ONE local-LLM call.

    Returns ({summary, key_points}, entities). This replaced two sequential
    generations (summarize, then extract) during ingestion — on a 7B local
    model that's a large slice of per-document processing time. Long docs
    still map-reduce their sections; the reduce call carries the document
    head so entities come from real text, not from summaries.

    `followup` is the classifier's trace (classify.classify(trace=...)).
    When the classifier read the whole document, the summary is asked as
    the next turn of that same conversation: Ollama and vLLM keep the
    previous prompt in their KV cache, so the document is not read a second
    time. Measured with qwen3:8b on the demo corpus: prompt reading per
    document 4.4-10.9s -> 1.7-3.5s, with the same summary length, key
    points and entity counts.
    """
    if (followup and followup.get("messages")
            and settings.llm_backend in ("ollama", "openai")
            and classify.sees_whole_document(markdown)):
        got = _followup_pass(followup)
        if got is not None:
            return got
    if len(markdown) <= _SINGLE_PASS_CHARS:
        return _combined_pass(markdown)
    if settings.summary_mode == "fast" and doc_id:
        got = _fast_long(markdown, doc_id)
        if got is not None:
            return got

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


# ---- fast summaries of long documents -----------------------------------

# Characters of excerpt the single call reads (fits the 4k-token context
# with the instructions and the reply).
_FAST_BUDGET = 7500
_EXCERPT_CHARS = 1100
_DEADLINE = re.compile(
    r"\b(deadline|due|by|before|not later than|last date|on or before|"
    r"within \d+ (?:days|weeks)|submit|valid till|expires?)\b", re.I)
_DATEISH = re.compile(
    r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}(?:st|nd|rd|th)? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|"
    r"nov|dec)[a-z]*)", re.I)


def _select_passages(chunks: list[dict]) -> list[dict]:
    """Representative passages of a long document, in reading order.

    Opening and closing passages always (purpose; conclusions, signatures).
    Then up to three passages that state a date with deadline language, so
    deadlines survive. The rest of the budget goes to maximal marginal
    relevance over the chunk embeddings: start from the passage closest to
    the document's centroid (its main topic), then keep taking whichever
    passage is most central while least similar to what is already picked,
    so the excerpts cover the document instead of repeating one section.
    """
    import numpy as np

    if not chunks:
        return []
    picked: list[int] = [0]
    if len(chunks) > 1:
        picked.append(len(chunks) - 1)
    dl = [i for i, c in enumerate(chunks)
          if i not in picked and _DEADLINE.search(c["text"])
          and _DATEISH.search(c["text"])]
    picked += dl[:3]

    vecs = np.asarray([c["embedding"] for c in chunks], dtype=float)
    vecs /= np.clip(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9, None)
    centroid = vecs.mean(axis=0)
    central = vecs @ centroid
    used = sum(min(len(chunks[i]["text"]), _EXCERPT_CHARS) for i in picked)
    while used < _FAST_BUDGET and len(picked) < len(chunks):
        sim_to_picked = (vecs @ vecs[picked].T).max(axis=1)
        score = 0.5 * central - 0.5 * sim_to_picked
        score[picked] = -np.inf
        best = int(score.argmax())
        picked.append(best)
        used += min(len(chunks[best]["text"]), _EXCERPT_CHARS)
    return [chunks[i] for i in sorted(set(picked))]


def _fast_long(markdown: str, doc_id: str) -> tuple[dict, dict] | None:
    """One model call over selected passages instead of map-reduce."""
    from app.pipeline import embed

    t0 = time.perf_counter()
    try:
        chunks = embed.doc_chunks(doc_id)
    except Exception as e:
        log.warning("Could not read passages for a fast summary (%s)", e)
        return None
    if len(chunks) < 3:
        return None
    chosen = _select_passages(chunks)
    excerpt = "\n\n[…]\n\n".join(c["text"][:_EXCERPT_CHARS] for c in chosen)
    log.info("Long document (%s chars, %d passages): summarising %d "
             "representative passages in one call", f"{len(markdown):,}",
             len(chunks), len(chosen))
    summary, entities = _combined_pass(
        excerpt,
        note=("The text below is representative excerpts, in order, from "
              f"a long document of about {len(markdown) // 1800 + 1} pages "
              "(gaps marked […]). Write the summary and key points for the "
              "WHOLE document, and extract entities from the excerpts."))
    # reference codes anywhere in the full text, not only the excerpts
    refs = list(dict.fromkeys((entities.get("reference_numbers") or [])
                              + extract.harvest_refs(markdown)))[:10]
    entities["reference_numbers"] = refs
    log.debug("Fast long-document summary in %.1fs", time.perf_counter() - t0)
    return summary, entities


def _parse_combined(raw: dict) -> tuple[dict, dict] | None:
    summary = str(raw.get("summary") or "").strip()
    points = [str(p).strip() for p in (raw.get("key_points") or [])
              if str(p).strip()][:8]
    if not summary:
        return None
    entities = extract.clean_entities(raw.get("entities") or {})
    issued = raw.get("issued_on")
    if isinstance(issued, str) and classify._DATE_RE.match(issued):
        entities["issued_on"] = issued
    return {"summary": summary, "key_points": points}, entities


def _followup_pass(trace: dict) -> tuple[dict, dict] | None:
    messages = trace["messages"] + [
        {"role": "assistant", "content": trace["reply"]},
        {"role": "user", "content": _FOLLOWUP},
    ]
    t0 = time.perf_counter()
    try:
        got = _parse_combined(parse_json(
            chat_messages(messages, temperature=0.0, json_mode=True)))
    except Exception as e:
        log.warning("Follow-up summary failed (%s) — asking from scratch", e)
        return None
    if got is None:
        log.warning("Follow-up summary came back empty — asking from scratch")
        return None
    log.debug("Summary continued the classifier's conversation (document "
              "already in the model's cache) — %.1fs", time.perf_counter() - t0)
    return got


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
        got = _parse_combined(chat_json(prompt, system=_COMBINED_SYSTEM))
        if got is not None:
            return got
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
