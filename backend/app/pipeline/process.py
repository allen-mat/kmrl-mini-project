"""End-to-end processing for a single file, tying the pipeline together.

    raw file
      ├─ CAD?  -> cad.catalogue() -> index metadata
      └─ else  -> convert -> classify -> summarize -> index
"""
import hashlib
from pathlib import Path

from app.pipeline import cad, classify, convert, embed, summarize


def _doc_id(path: Path) -> str:
    return hashlib.sha1(str(path.resolve()).encode()).hexdigest()[:16]


def process_file(path: Path) -> dict:
    """Process one file and index it. Returns a record describing the result."""
    path = Path(path)
    doc_id = _doc_id(path)

    if convert.is_cad(path):
        meta = cad.catalogue(path)
        embed.index_document(doc_id, meta["indexable_text"], {
            "filename": path.name, "asset_type": "cad_drawing",
        })
        return {"doc_id": doc_id, "kind": "cad", **meta}

    markdown = convert.to_markdown(path)
    classification = classify.classify(markdown)
    summary = summarize.summarize(markdown)

    embed.index_document(doc_id, markdown, {
        "filename": path.name,
        "department": classification["department"],
        "doc_type": classification["doc_type"],
        "date": classification["date"] or "",
        "subject": classification["subject"],
    })

    return {
        "doc_id": doc_id,
        "kind": "document",
        "filename": path.name,
        "classification": classification,
        "summary": summary,
        "markdown_chars": len(markdown),
    }
