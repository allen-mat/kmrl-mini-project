"""Upload + process a single document through the full pipeline."""
import tempfile
from pathlib import Path

from fastapi import APIRouter, UploadFile, File

from app.pipeline.process import process_file

router = APIRouter(prefix="/upload", tags=["upload"])


@router.post("")
async def upload(file: UploadFile = File(...)):
    """Accept a file, run convert→classify→summarize→index, return the record."""
    suffix = Path(file.filename or "upload").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = Path(tmp.name)

    # Preserve original name for nicer metadata/naming.
    named = tmp_path.with_name(file.filename or tmp_path.name)
    tmp_path.rename(named)

    try:
        return process_file(named)
    finally:
        named.unlink(missing_ok=True)
