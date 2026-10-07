"""Inbox watcher: drop files into data/inbox and they process themselves.

Polling (5s), stdlib-only — no OS-specific filesystem event dependency. A
file is picked up once its size is stable across two polls (so half-copied
files wait), processed through the normal pipeline, then moved to
inbox/processed/ or inbox/failed/. Originals are therefore never lost.
"""
import asyncio
import shutil
from pathlib import Path

from app.config import settings

POLL_SECONDS = 5


def _inbox() -> Path:
    p = Path(settings.inbox_dir)
    (p / "processed").mkdir(parents=True, exist_ok=True)
    (p / "failed").mkdir(parents=True, exist_ok=True)
    return p


def _candidates(inbox: Path) -> list[Path]:
    return [f for f in inbox.iterdir()
            if f.is_file() and not f.name.startswith(".")]


def _process_locked(f: Path, doc_id: str) -> dict:
    from app.pipeline.process import WORK_LOCK, process_file

    with WORK_LOCK:                 # same queue as uploads and the organizer
        return process_file(f)


async def watch_inbox() -> None:
    """Run forever; started as a background task on app startup."""
    from app import activity, auth
    from app.pipeline.process import _doc_id

    log = activity.get_logger("inbox")
    inbox = _inbox()
    log.info("Watching %s for new files (every %ds)", inbox, POLL_SECONDS)
    sizes: dict[str, int] = {}
    while True:
        try:
            for f in _candidates(inbox):
                size = f.stat().st_size
                if sizes.get(f.name) != size:      # still being copied?
                    sizes[f.name] = size
                    continue
                sizes.pop(f.name, None)
                doc_id = await asyncio.to_thread(_doc_id, f)
                activity.start_job(doc_id, f.name, source="inbox",
                                   size=f.stat().st_size)
                log.info("Picked up %s from the inbox", f.name,
                         extra={"doc_id": doc_id})
                try:
                    rec = await asyncio.to_thread(_process_locked, f, doc_id)
                    shutil.move(str(f), inbox / "processed" / f.name)
                    auth.audit("inbox", "auto_ingest",
                               f"{f.name} -> {rec.get('doc_id')}")
                except Exception as e:
                    shutil.move(str(f), inbox / "failed" / f.name)
                    log.error("%s moved to inbox/failed: %s", f.name, e,
                              extra={"doc_id": doc_id})
                    auth.audit("inbox", "auto_ingest_failed",
                               f"{f.name}: {e}")
        except Exception as e:
            log.warning("Inbox scan error: %s", e)  # never kill the loop
        await asyncio.sleep(POLL_SECONDS)
