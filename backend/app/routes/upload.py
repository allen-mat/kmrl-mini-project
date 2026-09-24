"""Upload: accept + validate the file fast, run the pipeline in the background.

The pipeline (convert → classify → summarize → index) takes tens of seconds
of local-LLM time per document, so the route no longer blocks on it. It
returns {doc_id, status: "processing"} immediately; clients poll
GET /documents/{doc_id} until status is "ready" (or "error").
"""
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from app import auth, store
from app.pipeline import convert
from app.pipeline.process import _doc_id, process_file

router = APIRouter(prefix="/upload", tags=["upload"])

SUPPORTED = (convert.CAD_EXTENSIONS | convert.TEXT_DOC_EXTENSIONS
             | convert.IMAGE_EXTENSIONS)

# One document at a time through the heavy pipeline: the local LLM serializes
# requests anyway, and this keeps Docling/MLX access single-threaded.
_WORK_LOCK = threading.Lock()


def _process_in_background(named: Path, tmp_dir: Path, doc_id: str) -> None:
    try:
        with _WORK_LOCK:
            process_file(named)
    except Exception as e:
        store.mark_error(doc_id, str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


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
        raise HTTPException(status_code=422,
                            detail=f"Unsupported format: {ext or safe_name}")

    tmp_dir = Path(tempfile.mkdtemp(prefix="kmrl_upload_"))
    named = tmp_dir / safe_name
    try:
        with named.open("wb") as out:
            out.write(await file.read())
        doc_id = _doc_id(named)                # content hash — cheap
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    store.save_pending(doc_id, safe_name)
    auth.audit(user["username"], "upload", f"{safe_name} -> {doc_id} (queued)")
    background.add_task(_process_in_background, named, tmp_dir, doc_id)
    return {"doc_id": doc_id, "filename": safe_name, "status": "processing"}
