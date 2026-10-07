"""End-to-end processing for a single file, tying the pipeline together.

    raw file
      ├─ already processed (same content hash)? -> reuse the stored record
      ├─ CAD?  -> cad.catalogue() -> index metadata
      └─ else  -> convert -> classify -> summarize -> index

Every stage runs inside `activity.stage`, so the Upload and Activity screens
see which step a document is on, how long each took, and every log line the
step produced.
"""
import hashlib
import threading
import time
from pathlib import Path

from app import activity, store
from app.pipeline import cad, classify, convert, embed, extract, summarize

log = activity.get_logger("pipeline")

# One document at a time through the heavy pipeline, whoever asked for it
# (upload, inbox watcher, organizer): the local LLM serializes requests
# anyway, and this keeps Docling/MLX access single-threaded.
WORK_LOCK = threading.Lock()


def _doc_id(path: Path) -> str:
    """Stable id from file *content* so re-uploads of the same doc dedupe."""
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def _reusable(doc_id: str) -> dict | None:
    """The stored record for this exact content, if it finished cleanly.

    Identical bytes produce an identical record, so running the LLM again
    buys nothing — and costs ~30s a file. This is what makes re-uploads
    instant and stops Organize paying for every file twice (dry run, then
    apply).
    """
    doc = store.get_document(doc_id)
    if not doc or doc["status"] != "ready" or not doc["chunks"]:
        return None
    if doc["kind"] == "cad":
        return {"doc_id": doc_id, "kind": "cad", **(doc["cad_meta"] or {})}
    return {
        "doc_id": doc_id,
        "kind": "document",
        "filename": doc["filename"],
        "classification": {k: doc[k] for k in ("department", "doc_type",
                                               "date", "subject",
                                               "confidence")},
        "summary": {"summary": doc["summary"],
                    "key_points": doc["key_points"]},
        "entities": doc["entities"],
        "language": doc["language"],
        "markdown_chars": len(doc["markdown"] or ""),
        "chunks_indexed": doc["chunks"],
        "reused": True,
    }


def process_file(path: Path, force: bool = False) -> dict:
    """Process one file and index it. Returns a record describing the result.

    `force=True` re-runs the whole pipeline even when this content was
    already processed (use after changing a model or prompt).
    """
    path = Path(path)
    doc_id = _doc_id(path)
    if not force and (rec := _reusable(doc_id)) is not None:
        log.info("%s already in the archive — reused its record, no "
                 "reprocessing", path.name, extra={"doc_id": doc_id})
        activity.finish_job(doc_id, reused=True)
        return rec

    t0 = time.perf_counter()
    try:
        rec = _run(path, doc_id)
    except Exception as e:
        log.error("%s failed: %s", path.name, e, exc_info=True,
                  extra={"doc_id": doc_id})
        activity.finish_job(doc_id, error=str(e))
        raise
    log.info("%s ready in %.1fs", path.name, time.perf_counter() - t0,
             extra={"doc_id": doc_id, "ms": (time.perf_counter() - t0) * 1000})
    activity.finish_job(doc_id)
    return rec


def _run(path: Path, doc_id: str) -> dict:
    if convert.is_cad(path):
        with activity.stage(doc_id, "convert", log) as st:
            meta = cad.catalogue(path)
            st["note"] = "catalogued, never converted"
            log.info("CAD drawing catalogued: %d layers, %d text annotations",
                     len(meta.get("layers") or []),
                     len(meta.get("text_entities") or []))
        with activity.stage(doc_id, "index", log) as st:
            n = embed.index_document(doc_id, meta["indexable_text"], {
                "filename": path.name, "asset_type": "cad_drawing",
                "department": "Engineering", "doc_type": "Drawing",
            })
            store.save_cad(doc_id, path.name, meta, n)
            st["note"] = f"{n} passages"
        return {"doc_id": doc_id, "kind": "cad", **meta}

    with activity.stage(doc_id, "convert", log) as st:
        markdown = convert.to_markdown(path)
        if not markdown.strip():
            raise ValueError("no text could be extracted from this file")
        st["note"] = f"{len(markdown):,} chars"

    with activity.stage(doc_id, "classify", log) as st:
        classification = classify.classify(markdown)
        st["note"] = (f"{classification['department']} · "
                      f"{classification['doc_type']}")
        log.info("Classified as %s / %s (%.0f%% confident)",
                 classification["department"], classification["doc_type"],
                 (classification.get("confidence") or 0) * 100)

    # summary + entities share one LLM call (classify stays separate: its
    # prompt is the fine-tuned adapter's interface)
    with activity.stage(doc_id, "summarize", log) as st:
        summary, entities = summarize.summarize_and_extract(markdown)
        language = extract.detect_language(markdown)
        n_dl = len((entities or {}).get("deadlines") or [])
        n_ref = len((entities or {}).get("reference_numbers") or [])
        st["note"] = f"{len(summary.get('key_points') or [])} key points"
        log.info("Summarised: %d key points, %d deadline(s), %d reference "
                 "number(s), language %s",
                 len(summary.get("key_points") or []), n_dl, n_ref, language)

    with activity.stage(doc_id, "index", log) as st:
        n = embed.index_document(doc_id, markdown, {
            "filename": path.name,
            "department": classification["department"],
            "doc_type": classification["doc_type"],
            "date": classification["date"] or "",
            "subject": classification["subject"],
        })
        store.save_document(doc_id, path.name, classification, summary,
                            markdown, n, entities=entities, language=language)
        st["note"] = f"{n} passages"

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
