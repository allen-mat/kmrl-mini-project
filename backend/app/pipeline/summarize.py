"""Summarize a document into a short abstract + key points."""
from app.pipeline.llm import chat

_SYSTEM = (
    "You summarize internal documents for Kochi Metro Rail Limited staff. "
    "Be factual and concise. Never invent details not present in the text."
)


def summarize(markdown: str) -> dict:
    """Return {summary, key_points}."""
    # For very long docs, summarize the head; a map-reduce pass can be added
    # later for full coverage. Head-only keeps the demo fast and cheap.
    excerpt = markdown[:8000]
    prompt = (
        "Summarize the following document in 2-3 sentences, then list 3-5 key "
        "points as bullet lines starting with '- '.\n\n"
        f"'''\n{excerpt}\n'''"
    )
    text = chat(prompt, system=_SYSTEM, temperature=0.3)

    # Split the prose summary from the bullet list.
    lines = text.splitlines()
    bullets = [l[2:].strip() for l in lines if l.strip().startswith("- ")]
    summary = " ".join(
        l.strip() for l in lines if l.strip() and not l.strip().startswith("- ")
    )
    return {"summary": summary, "key_points": bullets}
