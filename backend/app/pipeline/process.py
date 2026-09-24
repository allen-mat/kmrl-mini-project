"""End-to-end processing for a single file, tying the pipeline together.

    raw file
      ├─ CAD?  -> cad.catalogue() -> index metadata
      └─ else  -> convert -> classify -> summarize -> index
"""
import hashlib
from pathlib import Path

from app import store
from app.pipeline import cad, classify, convert, embed, extract, summarize


def _doc_id(path: Path) -> str:
    """Stable id from file *content* so re-uploads of the same doc dedupe."""
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def process_file(path: Path) -> dict:
    """Process one file and index it. Returns a record describing the result."""
    path = Path(path)
    doc_id = _doc_id(path)

    if convert.is_cad(path):
        meta = cad.catalogue(path)
        n = embed.index_document(doc_id, meta["indexable_text"], {
            "filename": path.name, "asset_type": "cad_drawing",
            "department": "Engineering", "doc_type": "Drawing",
        })
        store.save_cad(doc_id, path.name, meta, n)
        return {"doc_id": doc_id, "kind": "cad", **meta}

    markdown = convert.to_markdown(path)
    classification = classify.classify(markdown)
    # summary + entities share one LLM call (classify stays separate: its
    # prompt is the fine-tuned adapter's interface)
    summary, entities = summarize.summarize_and_extract(markdown)
    language = extract.detect_language(markdown)

    n = embed.index_document(doc_id, markdown, {
        "filename": path.name,
        "department": classification["department"],
        "doc_type": classification["doc_type"],
        "date": classification["date"] or "",
        "subject": classification["subject"],
    })
    store.save_document(doc_id, path.name, classification, summary,
                        markdown, n, entities=entities, language=language)

    return {
        "doc_id": doc_id,
        "kind": "document",
        "filename": path.name,
        "classification": classification,
        "summary": summary,
        "entities": entities,
        "language": language,
        "markdown_chars": len(markdown),
        "chunks_indexed": n,
    }
