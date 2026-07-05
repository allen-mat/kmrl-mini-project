"""Upload + process a single document through the full pipeline."""
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app import auth

from app.pipeline.process import process_file

router = APIRouter(prefix="/upload", tags=["upload"])


@router.post("")
async def upload(file: UploadFile = File(...),
                 user: dict = auth.Officer):
    """Accept a file, run convert→classify→summarize→index, return the record."""
    # A private temp DIR per upload: the file keeps its original name (nicer
    # metadata + correct extension routing) with no cross-upload collisions.
    tmp_dir = Path(tempfile.mkdtemp(prefix="kmrl_upload_"))
    safe_name = Path(file.filename or "upload.bin").name  # strip any path
    named = tmp_dir / safe_name
    try:
        with named.open("wb") as out:
            out.write(await file.read())
        rec = process_file(named)
        auth.audit(user["username"], "upload",
                   f"{safe_name} -> {rec.get('doc_id')}")
        return rec
    except ValueError as e:  # unsupported format etc. — client error
        raise HTTPException(status_code=422, detail=str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
