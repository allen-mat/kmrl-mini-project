"""Turn a classification into a consistent filename + destination folder.

Naming convention:
    {date}_{department}_{doctype}_{subject}.{ext}
    e.g. 2024-03-15_Engineering_Report_track-section-4.pdf

Folder convention:
    {organized}/{Department}/{DocType}/{Year}/
"""
import re
from datetime import date as _date
from pathlib import Path

from app.config import settings


def _slug(text: str, max_words: int = 6) -> str:
    words = re.sub(r"[^a-zA-Z0-9\s-]", "", text).lower().split()
    return "-".join(words[:max_words]) or "untitled"


def proposed_name(classification: dict, original: Path) -> str:
    d = classification.get("date") or _date.today().isoformat()
    dept = classification.get("department", "Administration")
    dtype = classification.get("doc_type", "Report")
    subject = _slug(classification.get("subject", original.stem))
    return f"{d}_{dept}_{dtype}_{subject}{original.suffix.lower()}"


def proposed_folder(classification: dict) -> Path:
    dept = classification.get("department", "Administration")
    dtype = classification.get("doc_type", "Report")
    d = classification.get("date") or _date.today().isoformat()
    year = d[:4]
    return Path(settings.organized_dir) / dept / dtype / year


def plan_destination(classification: dict, original: Path) -> Path:
    """Full target path (folder + new name). Caller decides copy vs move."""
    return proposed_folder(classification) / proposed_name(classification, original)
