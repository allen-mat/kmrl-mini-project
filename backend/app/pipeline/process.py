"""End-to-end processing for a single file, tying the pipeline together.

    raw file
      ├─ already processed (same content hash)? -> reuse the stored record
      ├─ CAD?  -> cad.catalogue() -> index metadata              (no LLM)
      └─ else  -> convert -> index            -> SEARCHABLE (seconds)
                   └─ phase 1: classify        -> labelled, filterable
                   └─ phase 2: summary + entities -> filled in

Why this order. The LLM is the slow part (~5-8s to classify, ~20s to
summarize, one request at a time), and the first things anyone does with a
new upload — search it, ask about it — need neither. So a document is
indexed and searchable as soon as it is read, without waiting for the
model at all, even while the model is busy with other files. Its labels
arrive a few seconds later and its summary after that. Classification
always runs before pending summaries, so a batch of uploads all get
labelled first instead of each waiting for every earlier file's summary.

Three kinds of work, three places:
  * reading and indexing (Docling/PyMuPDF/OCR, embeddings) run in the
    caller's thread under their own lock, so the next file is read and made
    searchable while the LLM works on the current one;
  * all LLM work goes through ONE worker thread (the local model serves one
    request at a time anyway) fed by a priority queue: phase 1 before
    phase 2, then first come first served;
  * CAD drawings never touch the LLM and finish in the caller's thread.

Every stage runs inside `activity.stage`, so the Upload and Activity
screens see which step a document is on and every log line it produced.
"""
import hashlib
import itertools
import queue
import threading
import time
from concurrent.futures import Future
from pathlib import Path

from app import activity, store
from app.pipeline import cad, classify, convert, embed, extract, summarize
from app.pipeline.llm import Preempted, preemptible

log = activity.get_logger("pipeline")

# Converters (Docling's models, Tesseract) run one file at a time.
CONVERT_LOCK = threading.Lock()

# Held by the LLM worker while it runs a task; /health reports it as "busy".
WORK_LOCK = threading.Lock()

_PHASE1, _PHASE2 = 0, 1
_QUEUE: "queue.PriorityQueue" = queue.PriorityQueue()
_SEQ = itertools.count()
_WORKER: threading.Thread | None = None
_WORKER_GUARD = threading.Lock()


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
    if doc["kind"] != "cad" and not doc["department"]:
        return None             # searchable but never classified: redo it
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


# ---- the LLM worker --------------------------------------------------------

def _ensure_worker() -> None:
    global _WORKER
    with _WORKER_GUARD:
        if _WORKER is None or not _WORKER.is_alive():
            _WORKER = threading.Thread(target=_work, name="llm-worker",
                                       daemon=True)
            _WORKER.start()


# People waiting on the model right now (an Ask, RTI or noting draft). While
# this is non-zero the worker starts no new task, and a summary already
# running is abandoned and redone later (llm.preemptible), so a question
# asked during a big upload waits at most for one short labelling call.
_INTERACTIVE = 0
_INTERACTIVE_LOCK = threading.Lock()


class interactive:
    """`with process.interactive():` around a request someone is waiting on."""

    def __enter__(self):
        global _INTERACTIVE
        with _INTERACTIVE_LOCK:
            _INTERACTIVE += 1

    def __exit__(self, *exc):
        global _INTERACTIVE
        with _INTERACTIVE_LOCK:
            _INTERACTIVE -= 1


def _work() -> None:
    while True:
        prio, seq, fn, fut = _QUEUE.get()
        if _INTERACTIVE > 0:
            # someone is waiting on the model: start nothing new until they
            # are answered (the document is already searchable), then resume
            # in the same order
            _QUEUE.put((prio, seq, fn, fut))
            time.sleep(0.2)
            continue
        if not fut.running() and not fut.set_running_or_notify_cancel():
            continue
        try:
            with WORK_LOCK:
                if prio == _PHASE2:
                    # someone asked a question: drop this summary mid-way
                    # and redo it once they have their answer
                    with preemptible(lambda: _INTERACTIVE > 0):
                        result = fn()
                else:
                    result = fn()
            fut.set_result(result)
        except Preempted:
            _QUEUE.put((prio, seq, fn, fut))        # same place in line
        except BaseException as e:          # noqa: BLE001 — hand it back
            fut.set_exception(e)


def _submit(priority: int, fn) -> Future:
    _ensure_worker()
    fut: Future = Future()
    _QUEUE.put((priority, next(_SEQ), fn, fut))
    return fut


def pending_summaries() -> int:
    """Phase-2 tasks waiting (approximate; for status displays)."""
    with _QUEUE.mutex:
        return sum(1 for item in _QUEUE.queue if item[0] == _PHASE2)


# ---- public entry point ----------------------------------------------------

def process_file(path: Path, force: bool = False,
                 wait: str = "summary") -> dict:
    """Process one file and index it. Returns a record describing the result.

    `wait` says how far to block:
      "searchable"  read + indexed (the upload route and inbox)
      "classified"  + department/type known (the organizer needs these)
      "summary"     + summary and entities (default; scripts and tests)
    Whatever isn't waited for still finishes in the background.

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
        with CONVERT_LOCK:
            if convert.is_cad(path):
                rec = _run_cad(path, doc_id)
                _log_ready(path, doc_id, t0)
                activity.finish_job(doc_id)
                return rec
            markdown = _convert(path, doc_id)
            language = extract.detect_language(markdown)
            n = _index(path, doc_id, markdown, None)
            store.save_document(doc_id, path.name, _UNCLASSIFIED,
                                {"summary": None, "key_points": []},
                                markdown, n, entities=None, language=language)
        _warm_lexical_index()
        log.info("%s searchable in %.1fs — labels and summary follow",
                 path.name, time.perf_counter() - t0,
                 extra={"doc_id": doc_id})
        activity.mark_enriching(doc_id)
        classified = _submit(
            _PHASE1, lambda: _phase1(path, doc_id, markdown, n, t0))
    except Exception as e:
        log.error("%s failed: %s", path.name, e, exc_info=True,
                  extra={"doc_id": doc_id})
        activity.finish_job(doc_id, error=str(e))
        raise

    rec = {"doc_id": doc_id, "kind": "document", "filename": path.name,
           "classification": None,
           "summary": {"summary": None, "key_points": []}, "entities": None,
           "language": language, "markdown_chars": len(markdown),
           "chunks_indexed": n}
    if wait == "searchable":
        return rec
    classification, summary_fut = classified.result()
    rec["classification"] = classification
    if wait == "summary":
        rec.update(summary_fut.result())
    return rec


_UNCLASSIFIED = {"department": None, "doc_type": None, "date": None,
                 "subject": None, "confidence": None}

# Re-embed small documents after classification so the identity line each
# chunk carries includes department/type/subject (it helps queries like
# "safety circular"). Big ones only get the metadata update — re-embedding
# 300 chunks would cost seconds for a marginal gain.
_REEMBED_MAX_CHUNKS = 40


def _index(path: Path, doc_id: str, markdown: str,
           classification: dict | None) -> int:
    meta = {"filename": path.name, "department": "", "doc_type": "",
            "date": "", "subject": ""}
    if classification:
        meta.update({k: classification[k] or "" for k in
                     ("department", "doc_type", "date", "subject")})
    with activity.stage(doc_id, "index", log) as st:
        n = embed.index_document(doc_id, markdown, meta)
        st["note"] = f"{n} passages"
    return n


def _warm_lexical_index() -> None:
    """Rebuild the BM25 index now, off the request path, so the first
    search after an upload doesn't pay for it."""
    def build():
        try:
            from app.pipeline import rank
            rank._bm25_index()
        except Exception as e:
            log.debug("BM25 pre-build skipped: %s", e)
    threading.Thread(target=build, name="bm25-warm", daemon=True).start()


def _log_ready(path: Path, doc_id: str, t0: float) -> None:
    ms = (time.perf_counter() - t0) * 1000
    log.info("%s ready in %.1fs", path.name, ms / 1000,
             extra={"doc_id": doc_id, "ms": ms})


def _run_cad(path: Path, doc_id: str) -> dict:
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


def _convert(path: Path, doc_id: str) -> str:
    with activity.stage(doc_id, "convert", log) as st:
        markdown = convert.to_markdown(path)
        if not markdown.strip():
            raise ValueError("no text could be extracted from this file")
        st["note"] = f"{len(markdown):,} chars"
    return markdown


def _phase1(path: Path, doc_id: str, markdown: str, n: int,
            t0: float) -> tuple[dict, Future]:
    """Classify, then put the labels on the stored record and the index."""
    with activity.stage(doc_id, "classify", log) as st:
        trace: dict = {}
        classification = classify.classify(markdown, trace=trace)
        st["note"] = (f"{classification['department']} · "
                      f"{classification['doc_type']}")
        log.info("Classified as %s / %s (%.0f%% confident)",
                 classification["department"], classification["doc_type"],
                 (classification.get("confidence") or 0) * 100)
        store.set_classification(doc_id, classification)
        stored = store.get_document_summary(doc_id) or {}
        if stored.get("corrected"):
            # re-read of a document a person relabelled: their labels stand,
            # in the index as in the store
            classification = {**classification,
                              "department": stored["department"],
                              "doc_type": stored["doc_type"]}
        if n <= _REEMBED_MAX_CHUNKS:
            embed.index_document(doc_id, markdown, {
                "filename": path.name,
                "department": classification["department"],
                "doc_type": classification["doc_type"],
                "date": classification["date"] or "",
                "subject": classification["subject"]})
        else:
            embed.update_doc_metadata(doc_id, {
                "department": classification["department"],
                "doc_type": classification["doc_type"],
                "date": classification["date"] or "",
                "subject": classification["subject"]})
        _warm_lexical_index()

    _log_ready(path, doc_id, t0)
    summary_fut = _submit(_PHASE2,
                          lambda: _phase2(path, doc_id, markdown, trace))
    return classification, summary_fut


def _correct_date(doc_id: str, markdown: str, entities: dict | None) -> None:
    """Fix the document date with what the summary pass learned.

    The classifier fills one `date` slot and often picks the most prominent
    date — on a report that is its deadline ("by 31 December 2026"). The
    summary pass reads for the issue date separately. Prefer that when the
    text really states it; else drop a date that is only a deadline.
    """
    entities = entities or {}
    doc = store.get_document(doc_id) or {}
    current = doc.get("date")
    issued = entities.get("issued_on")
    deadlines = {d.get("date") for d in entities.get("deadlines") or []}
    printed = classify.letterhead_date(markdown)
    if printed:
        new = printed
    elif issued and classify.date_in_text(issued, markdown):
        new = issued
    elif current and current in deadlines:
        new = None
    else:
        return
    if new == current:
        return
    store.set_date(doc_id, new)
    embed.update_doc_metadata(doc_id, {"date": new or ""})
    log.info("Document date set to %s (was %s, which is %s)", new or "none",
             current or "none",
             "a deadline" if current in deadlines else "not its issue date")


def _phase2(path: Path, doc_id: str, markdown: str, trace: dict) -> dict:
    """Summary + key points + entities, written onto the ready record.

    Asked as a follow-up to the classification when nothing else used the
    model in between, so the document is still in the model's cache.
    """
    try:
        with activity.stage(doc_id, "summarize", log) as st:
            summary, entities = summarize.summarize_and_extract(
                markdown, followup=trace, doc_id=doc_id)
            entities = extract.ground(entities, markdown)
            store.update_enrichment(doc_id, summary, entities)
            _correct_date(doc_id, markdown, entities)
            n_dl = len((entities or {}).get("deadlines") or [])
            n_ref = len((entities or {}).get("reference_numbers") or [])
            st["note"] = f"{len(summary.get('key_points') or [])} key points"
            log.info("Summarised: %d key points, %d deadline(s), %d "
                     "reference number(s)",
                     len(summary.get("key_points") or []), n_dl, n_ref)
    except Exception as e:
        # the document stays ready and searchable; only the summary is missing
        log.warning("Summary for %s failed: %s", path.name, e,
                    extra={"doc_id": doc_id})
        activity.finish_job(doc_id)
        return {}
    activity.finish_job(doc_id)
    return {"summary": summary, "entities": entities}
