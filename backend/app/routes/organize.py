"""Batch-organize API: preview (dry-run) and apply.

Hard rule #4: the organizer COPIES files into data/organized — it never
moves or deletes originals. `/organize/plan` is read-only; `/organize/apply`
copies exactly the plan it returns.
"""
import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import auth
from app.config import settings
from app.pipeline import convert, organize
from app.pipeline.process import process_file

router = APIRouter(prefix="/organize", tags=["organize"])

SKIP_NAMES = {".ds_store", "thumbs.db"}


class OrganizeRequest(BaseModel):
    folder: str | None = None  # defaults to data/archive
    apply: bool = False


def _resolve_folder(folder: str | None) -> Path:
    path = Path(folder) if folder else Path(settings.archive_dir)
    if not path.is_dir():
        raise HTTPException(status_code=400, detail=f"not a folder: {path}")
    return path


def _plan_folder(folder: Path, apply: bool) -> dict:
    entries, errors = [], []
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.name.lower() not in SKIP_NAMES
             and not p.name.startswith(".")]

    for path in files:
        try:
            record = process_file(path)
        except Exception as e:
            errors.append({"file": path.name, "error": str(e)})
            continue

        if record["kind"] == "cad":
            entries.append({
                "file": path.name, "kind": "cad",
                "action": "catalogued (never converted, never renamed)",
                "destination": None,
            })
            continue

        cls = record["classification"]
        dest = organize.plan_destination(cls, path)
        entry = {
            "file": path.name, "kind": "document",
            "department": cls["department"], "doc_type": cls["doc_type"],
            "confidence": cls["confidence"],
            "destination": str(dest),
        }
        if apply:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)  # copy — never move/delete originals
            entry["action"] = "copied"
        else:
            entry["action"] = "planned (dry run)"
        entries.append(entry)

    return {
        "folder": str(folder),
        "mode": "apply" if apply else "dry_run",
        "planned": len(entries),
        "failed": len(errors),
        "entries": entries,
        "errors": errors,
    }


@router.post("/plan")
def plan(req: OrganizeRequest):
    """Dry run: classify every file and return the rename/sort plan."""
    return _plan_folder(_resolve_folder(req.folder), apply=False)


@router.post("/apply")
def apply(req: OrganizeRequest, user: dict = auth.Officer):
    """Execute the plan: COPY files into the organized structure."""
    result = _plan_folder(_resolve_folder(req.folder), apply=True)
    auth.audit(user["username"], "organize_apply",
               f"{req.folder}: {result['organized']} copied, "
               f"{result['failed']} failed")
    return result
