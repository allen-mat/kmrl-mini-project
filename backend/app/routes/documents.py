"""List and inspect processed documents (backed by the SQLite store)."""
from fastapi import APIRouter, HTTPException, Query

from app import store
from app.config import settings

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("")
def list_documents(department: str | None = Query(None),
                   doc_type: str | None = Query(None),
                   limit: int = Query(200, ge=1, le=1000)):
    """All processed documents, newest first, optionally filtered."""
    return {
        "documents": store.list_documents(department, doc_type, limit),
        "departments": settings.departments,
        "doc_types": settings.doc_types,
    }


@router.get("/stats")
def document_stats():
    """Archive overview: totals by department and doc type."""
    return store.stats()


@router.get("/duplicates")
def duplicate_documents(threshold: float = Query(0.9, ge=0.5, le=1.0)):
    """Near-duplicate pairs across the archive (mean-embedding cosine).

    Exact copies never reach the index (content-hash ids), so hits here are
    re-scans, revisions, or renamed copies worth a human look.
    """
    from app.pipeline import embed
    return {"threshold": threshold, "pairs": embed.find_duplicates(threshold)}


@router.get("/{doc_id}")
def get_document(doc_id: str):
    """Full record: classification, summary, key points, markdown/CAD meta."""
    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    return doc


@router.get("/{doc_id}/similar")
def similar_documents(doc_id: str, k: int = Query(4, ge=1, le=10)):
    """Related documents by embedding similarity (excludes the doc itself)."""
    from app.pipeline import embed
    if store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="document not found")
    return {"doc_id": doc_id, "similar": embed.similar_to(doc_id, k=k)}
