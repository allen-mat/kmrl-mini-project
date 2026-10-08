"""Keep each uploaded file, so a document can be re-read later and its
original downloaded.

Uploads used to be deleted once read. Then an improvement to reading — the
OCR fix for scanned PDFs whose scanner text layer was garbage — could not
reach anything already in the archive, and the archive held no copy of the
signed original. Files are stored once, by content hash (the document id),
under <data>/originals/. Inbox files are found where the watcher moved them.
"""
import shutil
from pathlib import Path

from app.config import settings


def _dir() -> Path:
    d = Path(settings.chroma_dir).parent / "originals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def keep(path: Path, doc_id: str) -> None:
    dest = _dir() / f"{doc_id}{path.suffix.lower()}"
    if not dest.exists():
        shutil.copy2(path, dest)


def find(doc_id: str, filename: str | None = None) -> Path | None:
    """The stored original for this document, if there is one."""
    hit = next(iter(sorted(_dir().glob(f"{doc_id}.*"))), None)
    if hit:
        return hit
    if filename:                      # picked up from the inbox
        from app.pipeline.process import _doc_id

        p = Path(settings.inbox_dir) / "processed" / filename
        if p.is_file() and _doc_id(p) == doc_id:
            return p
    return None
