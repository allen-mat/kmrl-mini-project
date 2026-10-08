"""Upload: accept + validate the file fast, run the pipeline in the background.

The pipeline (convert → classify → summarize → index) takes tens of seconds
of local-LLM time per document, so the route never blocks on it. It returns
{doc_id, status: "processing"} immediately; clients follow progress through
GET /activity/jobs (stage by stage) or poll GET /documents/{doc_id}.

A file whose exact content is already in the archive comes back
{status: "ready", reused: true} with no processing at all.
"""
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from app.config import settings
from app import activity, auth, originals, store
from app.pipeline import convert
from app.pipeline.process import _doc_id, process_file

router = APIRouter(prefix="/upload", tags=["upload"])
log = activity.get_logger("upload")

SUPPORTED = (convert.CAD_EXTENSIONS | convert.TEXT_DOC_EXTENSIONS
             | convert.IMAGE_EXTENSIONS)

@router.get("/limits")
def limits():
    """What the upload screen may send: size cap and file extensions."""
    return {"max_mb": settings.max_upload_mb,
            "extensions": sorted(SUPPORTED)}


def _process_in_background(named: Path, tmp_dir: Path, doc_id: str) -> None:
    # Reads the file in this thread (overlapping the model's work on earlier
    # uploads), then returns once the document is searchable; its summary
    # is filled in by the pipeline's worker afterwards.
    try:
        originals.keep(named, doc_id)
    except OSError as e:
        log.warning("Could not keep a copy of %s: %s", named.name, e)
    try:
        process_file(named, wait="searchable")
    except Exception as e:
        store.mark_error(doc_id, str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _size(n: int) -> str:
    return f"{n / 1_048_576:.1f} MB" if n >= 1_048_576 else f"{n / 1024:.0f} KB"


@router.post("")
async def upload(background: BackgroundTasks,
                 file: UploadFile = File(...),
                 user: dict = auth.Officer):
    """Accept a file, queue processing, return the doc_id to poll."""
    # A private temp DIR per upload: the file keeps its original name (nicer
    # metadata + correct extension routing) with no cross-upload collisions.
    safe_name = Path(file.filename or "upload.bin").name  # strip any path
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED:
        log.warning("Rejected %s: unsupported format %s", safe_name,
                    ext or "(none)")
        raise HTTPException(status_code=422,
                            detail=f"Unsupported format: {ext or safe_name}")

    tmp_dir = Path(tempfile.mkdtemp(prefix="kmrl_upload_"))
    named = tmp_dir / safe_name
    limit = settings.max_upload_mb * 1_048_576
    size = 0
    try:
        # streamed to disk in 1 MB pieces: a huge file never sits in memory,
        # and one over the limit is refused as soon as it crosses it
        with open(named, "wb") as out:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File is larger than {settings.max_upload_mb} MB")
                out.write(chunk)
        if size == 0:
            raise HTTPException(status_code=422, detail="File is empty")
        doc_id = _doc_id(named)                # content hash — cheap
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    existing = store.get_document_summary(doc_id)
    if (existing and existing["status"] == "ready" and existing["chunks"]
            and (existing["department"] or existing["kind"] == "cad")):
        if existing.get("hidden"):
            # uploading a removed document again is how people undo it
            store.set_removed(doc_id, False)
            log.info("%s was removed earlier — restored it to the archive",
                     safe_name, extra={"doc_id": doc_id})
        shutil.rmtree(tmp_dir, ignore_errors=True)
        log.info("%s is already in the archive (same content as %s) — "
                 "nothing to do", safe_name, existing["filename"],
                 extra={"doc_id": doc_id})
        return {"doc_id": doc_id, "filename": safe_name, "status": "ready",
                "reused": True}

    store.save_pending(doc_id, safe_name)
    activity.start_job(doc_id, safe_name, source=user["username"],
                       size=size)
    ahead = sum(1 for j in activity.jobs()
                if j["status"] in ("queued", "running") and j["doc_id"] != doc_id)
    # (documents whose summary is still being written don't hold this one up)
    log.info("Received %s (%s) from %s — queued%s", safe_name,
             _size(size), user["username"],
             f", {ahead} ahead of it" if ahead else "",
             extra={"doc_id": doc_id})
    auth.audit(user["username"], "upload", f"{safe_name} -> {doc_id} (queued)")
    background.add_task(_process_in_background, named, tmp_dir, doc_id)
    return {"doc_id": doc_id, "filename": safe_name, "status": "processing"}
