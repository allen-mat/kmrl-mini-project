"""Summarize a document into a short abstract + key points.

Short docs are summarized in one pass. Long docs get a map-reduce pass:
each section is summarized first, then the section summaries are combined —
so page 40 of a long report still influences the final abstract.
"""
from app.pipeline.llm import chat

_SYSTEM = (
    "You summarize internal documents for Kochi Metro Rail Limited staff. "
    "Be factual and concise. Never invent details not present in the text."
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
