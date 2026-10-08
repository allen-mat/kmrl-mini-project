"""Actions on one document: remove from / restore to the archive, re-read
it from its original, and download that original.

Registered before routes/documents.py so "/documents/removed" isn't taken
for a document id.
"""
from fastapi import APIRouter, BackgroundTasks, HTTPException

from app import auth, store

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/removed")
def removed_documents(user: dict = auth.Officer):
    """Documents taken out of the archive, newest first, for restoring."""
    return {"documents": store.list_removed()}


@router.post("/{doc_id}/remove")
def remove_document(doc_id: str, user: dict = auth.Officer):
    """Take a wrongly uploaded document out of the archive (soft, undoable)."""
    doc = store.set_removed(doc_id, True)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    auth.audit(user["username"], "document_removed",
               f"{doc_id}: {doc['filename']}")
    return doc


@router.post("/{doc_id}/restore")
def restore_document(doc_id: str, user: dict = auth.Officer):
    doc = store.set_removed(doc_id, False)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    auth.audit(user["username"], "document_restored",
               f"{doc_id}: {doc['filename']}")
    return doc


@router.get("/{doc_id}/original")
def download_original(doc_id: str):
    """The file exactly as it was uploaded."""
    from fastapi.responses import FileResponse

    from app import originals

    doc = store.get_document_summary(doc_id)
    path = originals.find(doc_id, doc and doc["filename"])
    if doc is None or path is None:
        raise HTTPException(status_code=404,
                            detail="no original kept for this document")
    return FileResponse(path, filename=doc["filename"])


@router.post("/{doc_id}/reprocess")
def reprocess(doc_id: str, background: BackgroundTasks,
              user: dict = auth.Officer):
    """Read the document again from its original with the current pipeline
    (after an OCR or model improvement). Searchable throughout; labels and
    summary are refreshed in the background."""
    import shutil
    import tempfile
    from pathlib import Path

    from app import activity, originals
    from app.pipeline.process import process_file

    doc = store.get_document_summary(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    src = originals.find(doc_id, doc["filename"])
    if src is None:
        raise HTTPException(
            status_code=409,
            detail="The original file wasn't kept (it was uploaded before "
                   "originals were stored). Upload it again to re-read it.")
    tmp = Path(tempfile.mkdtemp(prefix="kmrl_reread_"))
    named = tmp / Path(doc["filename"]).name
    shutil.copy2(src, named)
    activity.start_job(doc_id, named.name, source=user["username"],
                       size=named.stat().st_size)

    def run():
        try:
            process_file(named, force=True, wait="searchable")
        except Exception as e:
            store.mark_error(doc_id, str(e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    background.add_task(run)
    auth.audit(user["username"], "document_reprocessed",
               f"{doc_id}: {doc['filename']}")
    return {"doc_id": doc_id, "status": "processing"}
