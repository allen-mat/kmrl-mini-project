"""Batch-organize API: preview (dry-run) and apply.

Hard rule #4: the organizer COPIES files into data/organized — it never
moves or deletes originals. `/organize/plan` is read-only; `/organize/apply`
copies exactly the plan it returns.
"""
import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import activity, auth
from app.config import PROJECT_ROOT, settings
from app.pipeline import convert, organize
from app.pipeline.process import _doc_id, process_file

router = APIRouter(prefix="/organize", tags=["organize"])
log = activity.get_logger("organize")

SKIP_NAMES = {".ds_store", "thumbs.db"}


class OrganizeRequest(BaseModel):
    folder: str | None = None  # defaults to data/archive
    apply: bool = False


# data/ subfolders that hold the app's own state, never documents to sort
_INTERNAL = {"chroma_db", "organized", "inbox", "backups", "results",
             "dataset", "finetune", "adapters", "qwen3", "archive"}


def _doc_files(folder: Path) -> list[Path]:
    from app.routes.upload import SUPPORTED

    return [p for p in folder.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED
            and not any(part.startswith(".") for part in
                        p.relative_to(folder).parts)]


def _suggestions() -> list[dict]:
    """Folders worth organizing: the archive folder, then data/* folders
    that actually contain documents (internal state folders excluded)."""
    found = []
    candidates = [Path(settings.archive_dir)] + sorted(
        p for p in (PROJECT_ROOT / "data").glob("*")
        if p.is_dir() and p.name not in _INTERNAL
        and not p.name.startswith("."))
    for folder in candidates:
        if not folder.is_dir():
            continue
        n = len(_doc_files(folder))
        if n:
            try:
                shown = str(folder.relative_to(PROJECT_ROOT))
            except ValueError:
                shown = str(folder)
            found.append({"path": shown, "files": n})
    return found


def _resolve_folder(folder: str | None) -> Path:
    if not folder:
        path = Path(settings.archive_dir)
        if not path.is_dir() or not _doc_files(path):
            tips = ", ".join(f"{s['path']} ({s['files']} files)"
                             for s in _suggestions()[:3])
            raise HTTPException(
                status_code=400,
                detail=f"The default folder {path.name}/ has no documents. "
                       "Type a folder path"
                       + (f" — for example {tips}." if tips else "."))
        return path
    path = Path(folder).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path      # same answer whatever the cwd
    if not path.is_dir():
        raise HTTPException(status_code=400, detail=f"not a folder: {path}")
    return path


def _plan_folder(folder: Path, apply: bool) -> dict:
    entries, errors = [], []
    # skip hidden files AND anything inside a hidden folder: data/demo_corpus
    # keeps its generator drafts in .raw/, and a preview ingested all twelve
    # of them as extra documents
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.name.lower() not in SKIP_NAMES
             and not any(part.startswith(".")
                         for part in p.relative_to(folder).parts)]

    taken: set[Path] = set()           # destinations used in this run
    mode = "apply" if apply else "dry run"
    log.info("Organize (%s): %d file(s) in %s", mode, len(files), folder)
    for i, path in enumerate(files, 1):
        try:
            doc_id = _doc_id(path)
            activity.start_job(doc_id, path.name, source="organize",
                               size=path.stat().st_size)
            log.info("[%d/%d] %s", i, len(files), path.name,
                     extra={"doc_id": doc_id})
            # only the classification is needed to place the file;
            # summaries are filled in after the plan comes back
            record = process_file(path, wait="classified")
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
        dest = organize.unique_destination(
            organize.plan_destination(cls, path), path, taken)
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

    log.info("Organize (%s) finished: %d planned, %d failed", mode,
             len(entries), len(errors))
    return {
        "folder": str(folder),
        "mode": "apply" if apply else "dry_run",
        "planned": len(entries),
        "failed": len(errors),
        "entries": entries,
        "errors": errors,
    }


@router.get("/folders")
def folders():
    """Folders that contain documents, for the Organize screen to offer."""
    return {"folders": _suggestions()}


@router.post("/plan")
def plan(req: OrganizeRequest):
    """Dry run: classify every file and return the rename/sort plan."""
    return _plan_folder(_resolve_folder(req.folder), apply=False)


@router.post("/apply")
def apply(req: OrganizeRequest, user: dict = auth.Officer):
    """Execute the plan: COPY files into the organized structure."""
    result = _plan_folder(_resolve_folder(req.folder), apply=True)
    auth.audit(user["username"], "organize_apply",
               f"{req.folder}: {result['planned']} copied, "
               f"{result['failed']} failed")
    return result
