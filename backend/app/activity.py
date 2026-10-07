"""Live activity: a structured log the UI can watch, plus per-upload jobs.

Two things live here, both in memory and both thread-safe:

  * a ring buffer of log events. Everything the backend reports through the
    `kmrl.*` loggers lands here (and in data/kmrl.log on disk), so the
    Activity screen can stream what the system is doing as it does it:
    conversions, LLM calls with token counts, indexing, searches, errors.
  * a job table: one row per document moving through the pipeline, with the
    stage it is in and how long every finished stage took. The Upload screen
    renders it as a stepper.

`stage()` ties the two together: it times a block, updates the job, and logs
the outcome. It also sets a context variable with the current doc_id, so log
lines emitted deep inside the pipeline (an LLM call, an OCR page) are
attributed to the right document without threading the id through every
function signature.
"""
import contextvars
import itertools
import logging
import threading
import time
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import settings

STAGES = ("queued", "convert", "classify", "index", "summarize")

current_doc: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_doc", default=None)

_LOCK = threading.Lock()
_EVENTS: deque = deque(maxlen=3000)
_SEQ = itertools.count(1)
_JOBS: dict[str, dict] = {}
_JOB_ORDER: deque = deque(maxlen=100)
_JOBS_VERSION = 0


def log_path() -> Path:
    # next to documents.db, so each deployment (e.g. the qwen3 demo, which
    # moves chroma_dir) keeps its own log file
    return Path(settings.chroma_dir).parent / "kmrl.log"


def get_logger(name: str) -> logging.Logger:
    """`get_logger("upload")` -> the `kmrl.upload` logger."""
    setup()
    return logging.getLogger(f"kmrl.{name}")


class _RingHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            event = {
                "id": next(_SEQ),
                "ts": datetime.fromtimestamp(
                    record.created, timezone.utc).isoformat(),
                "level": record.levelname.lower(),
                "source": record.name.removeprefix("kmrl."),
                "message": record.getMessage(),
                "doc_id": getattr(record, "doc_id", None) or current_doc.get(),
            }
            ms = getattr(record, "ms", None)
            if ms is not None:
                event["ms"] = round(ms)
            if record.exc_info and record.exc_info[1] is not None:
                event["detail"] = repr(record.exc_info[1])[:500]
            with _LOCK:
                _EVENTS.append(event)
        except Exception:
            self.handleError(record)


_SETUP_DONE = False


def setup() -> None:
    """Attach the ring buffer and the rotating file log (idempotent)."""
    global _SETUP_DONE
    if _SETUP_DONE:
        return
    _SETUP_DONE = True
    root = logging.getLogger("kmrl")
    root.setLevel(logging.DEBUG)
    root.propagate = False
    root.addHandler(_RingHandler(level=logging.DEBUG))
    if settings.log_file:
        _add_file_handler(root)
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(levelname)s:     [%(name)s] "
                                           "%(message)s"))
    root.addHandler(console)


def _add_file_handler(root: logging.Logger) -> None:
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(path, maxBytes=2_000_000, backupCount=3,
                                 encoding="utf-8")
        fh.setLevel(logging.INFO)
        fh.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)-7s %(name)-14s %(message)s"))
        root.addHandler(fh)
    except OSError:
        pass                    # read-only disk: the live view still works


def events(after: int = 0, limit: int = 500,
           doc_id: str | None = None) -> list[dict]:
    with _LOCK:
        out = [e for e in _EVENTS if e["id"] > after
               and (doc_id is None or e["doc_id"] == doc_id)]
    return out[-limit:]


def last_event_id() -> int:
    with _LOCK:
        return _EVENTS[-1]["id"] if _EVENTS else 0


# ---- jobs ----------------------------------------------------------------

def _touch() -> None:
    global _JOBS_VERSION
    _JOBS_VERSION += 1


def jobs_version() -> int:
    return _JOBS_VERSION


def start_job(doc_id: str, filename: str, source: str = "upload",
              size: int | None = None) -> None:
    """Register a document as queued for the pipeline."""
    now = time.time()
    with _LOCK:
        _JOBS[doc_id] = {
            "doc_id": doc_id, "filename": filename, "source": source,
            "size": size, "status": "queued", "stage": "queued",
            "started": now, "finished": None, "error": None,
            "stages": {"queued": {"start": now, "ms": None}},
        }
        if doc_id in _JOB_ORDER:
            _JOB_ORDER.remove(doc_id)
        _JOB_ORDER.append(doc_id)
        for old in list(_JOBS):
            if old not in _JOB_ORDER:
                del _JOBS[old]
        _touch()


def _set_stage(doc_id: str, name: str) -> None:
    now = time.time()
    with _LOCK:
        job = _JOBS.get(doc_id)
        if job is None:
            return
        prev = job["stages"].get(job["stage"])
        if prev and prev["ms"] is None:
            prev["ms"] = (now - prev["start"]) * 1000
        job["stage"] = name
        # once a document is searchable, later stages don't make it "busy"
        job["status"] = "enriching" if job.get("usable_ms") else "running"
        job["stages"][name] = {"start": now, "ms": None}
        _touch()


def _end_stage(doc_id: str, name: str, note: str | None = None) -> None:
    with _LOCK:
        job = _JOBS.get(doc_id)
        st = job and job["stages"].get(name)
        if st and st["ms"] is None:
            st["ms"] = (time.time() - st["start"]) * 1000
            if note:
                st["note"] = note
            _touch()


def mark_waiting(doc_id: str) -> None:
    """Read and waiting for the model (stages so far stay recorded)."""
    _settle(doc_id, "queued")


def mark_enriching(doc_id: str) -> None:
    """Usable now — classified and searchable — with the summary to come."""
    _settle(doc_id, "enriching")


def _settle(doc_id: str, status: str) -> None:
    now = time.time()
    with _LOCK:
        job = _JOBS.get(doc_id)
        if job is None:
            return
        cur = job["stages"].get(job["stage"])
        if cur and cur["ms"] is None:
            cur["ms"] = (now - cur["start"]) * 1000
        job["status"] = status
        if status == "enriching":
            job["usable_ms"] = round((now - job["started"]) * 1000)
        _touch()


def finish_job(doc_id: str, error: str | None = None,
               reused: bool = False) -> None:
    now = time.time()
    with _LOCK:
        job = _JOBS.get(doc_id)
        if job is None:
            return
        for st in job["stages"].values():
            if st["ms"] is None:
                st["ms"] = (now - st["start"]) * 1000
        job["finished"] = now
        job["status"] = "error" if error else "ready"
        job["stage"] = "error" if error else "done"
        job["error"] = error
        job["reused"] = reused
        _touch()


def jobs() -> list[dict]:
    """Recent jobs, newest first, with queue positions for waiting ones."""
    with _LOCK:
        rows = [dict(_JOBS[d], stages={k: dict(v) for k, v in
                                       _JOBS[d]["stages"].items()})
                for d in reversed(_JOB_ORDER) if d in _JOBS]
    waiting = sorted((r for r in rows if r["status"] == "queued"),
                     key=lambda r: r["started"])
    for pos, r in enumerate(waiting, 1):
        r["queue_position"] = pos
    now = time.time()
    for r in rows:
        r["elapsed_ms"] = round(((r["finished"] or now) - r["started"]) * 1000)
    return rows


@contextmanager
def stage(doc_id: str, name: str, log: logging.Logger | None = None):
    """Time one pipeline stage for a job and attribute logs inside it.

    Yields a dict; set `info["note"]` to a short result ("3 passages") and
    it is shown next to the stage's duration.
    """
    token = current_doc.set(doc_id)
    _set_stage(doc_id, name)
    info: dict = {}
    t0 = time.perf_counter()
    try:
        yield info
    except Exception:
        (log or get_logger("pipeline")).warning(
            "%s failed after %.1fs", name, time.perf_counter() - t0,
            extra={"doc_id": doc_id})
        raise
    else:
        _end_stage(doc_id, name, info.get("note"))
    finally:
        current_doc.reset(token)
