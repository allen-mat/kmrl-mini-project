"""Turn a classification into a consistent filename + destination folder.

Naming convention:
    {date}_{department}_{doctype}_{subject}.{ext}
    e.g. 2024-03-15_Engineering_Report_track-section-4.pdf

Folder convention:
    {organized}/{Department}/{DocType}/{Year}/

A document that states no date is filed as "undated" — stamping it with
the day it was organized would read as its issue date.
"""
import filecmp
import re
from pathlib import Path

from app.config import settings


UNDATED = "undated"


def _slug(text: str, max_words: int = 6) -> str:
    words = re.sub(r"[^a-zA-Z0-9\s-]", "", text).lower().split()
    return "-".join(words[:max_words]) or "untitled"


def proposed_name(classification: dict, original: Path) -> str:
    d = classification.get("date") or UNDATED
    dept = classification.get("department", "Administration")
    dtype = classification.get("doc_type", "Report")
    subject = _slug(classification.get("subject") or original.stem)
    return f"{d}_{dept}_{dtype}_{subject}{original.suffix.lower()}"


def proposed_folder(classification: dict) -> Path:
    dept = classification.get("department", "Administration")
    dtype = classification.get("doc_type", "Report")
    d = classification.get("date") or UNDATED
    year = d[:4] if d != UNDATED else UNDATED
    return Path(settings.organized_dir) / dept / dtype / year


def plan_destination(classification: dict, original: Path) -> Path:
    """Full target path (folder + new name). Caller decides copy vs move."""
    return proposed_folder(classification) / proposed_name(classification, original)


def unique_destination(dest: Path, source: Path, taken: set[Path]) -> Path:
    """`dest`, or `dest` with _2, _3… when another file already has that
    name — two different invoices with the same subject and date used to
    overwrite each other. Re-applying the same file reuses its copy."""
    candidate, n = dest, 1
    while candidate in taken or (
            candidate.exists()
            and not filecmp.cmp(candidate, source, shallow=False)):
        n += 1
        candidate = dest.with_name(f"{dest.stem}_{n}{dest.suffix}")
    taken.add(candidate)
    return candidate
