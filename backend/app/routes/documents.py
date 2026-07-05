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


@router.get("/export.csv")
def export_inventory_csv():
    """The whole archive inventory as CSV — for the admin who lives in Excel."""
    import csv
    import io

    from fastapi.responses import Response

    cols = ["doc_id", "filename", "kind", "department", "doc_type", "date",
            "subject", "confidence", "chunks", "processed_at"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for rec in store.list_documents(limit=10000):
        w.writerow(rec)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition":
                 'attachment; filename="kmrl_archive_inventory.csv"'},
    )


@router.get("/{doc_id}")
def get_document(doc_id: str):
    """Full record: classification, summary, key points, markdown/CAD meta."""
    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    return doc


@router.get("/{doc_id}/markdown")
def download_markdown(doc_id: str):
    """The document's normalized Markdown as a downloadable file."""
    from fastapi.responses import Response

    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    if doc.get("kind") == "cad" or not doc.get("markdown"):
        raise HTTPException(status_code=400,
                            detail="CAD files are catalogued, not converted")
    stem = (doc.get("filename") or doc_id).rsplit(".", 1)[0]
    return Response(
        content=doc["markdown"],
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition":
                 f'attachment; filename="{stem}.md"'},
    )


@router.get("/{doc_id}/similar")
def similar_documents(doc_id: str, k: int = Query(4, ge=1, le=10)):
    """Related documents by embedding similarity (excludes the doc itself)."""
    from app.pipeline import embed
    if store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="document not found")
    return {"doc_id": doc_id, "similar": embed.similar_to(doc_id, k=k)}
