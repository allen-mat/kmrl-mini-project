"""List and inspect processed documents (backed by the SQLite store)."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app import auth, store
from app.config import settings

router = APIRouter(prefix="/documents", tags=["documents"])


class LabelPatch(BaseModel):
    department: str | None = None
    doc_type: str | None = None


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


@router.get("/corrections/export.jsonl")
def export_corrections_jsonl():
    """Human-corrected labels as training-format JSONL.

    Every row a human fixes through the UI becomes a labeled example in the
    exact shape generate_dataset.py emits — real feedback that can be mixed
    into the next fine-tune round.
    """
    import json

    from fastapi.responses import Response

    lines = [json.dumps({"text": r["markdown"], "department": r["department"],
                         "doc_type": r["doc_type"]})
             for r in store.list_corrections()]
    return Response(
        content="\n".join(lines) + ("\n" if lines else ""),
        media_type="application/jsonl",
        headers={"Content-Disposition":
                 'attachment; filename="kmrl_corrections.jsonl"'},
    )


@router.get("/actions")
def upcoming_actions():
    """Deadlines and action items extracted across the archive, soonest
    first (undated ones last) — the 'what needs attention' feed."""
    import json as _json

    items = []
    with store._conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, department, entities FROM documents "
            "WHERE entities IS NOT NULL").fetchall()
    for r in rows:
        ent = _json.loads(r["entities"] or "{}")
        for d in ent.get("deadlines", []):
            items.append({"doc_id": r["doc_id"], "filename": r["filename"],
                          "department": r["department"],
                          "date": d.get("date"), "what": d.get("what")})
    items.sort(key=lambda i: (i["date"] is None, i["date"] or ""))
    return {"actions": items}


@router.get("/review")
def review_queue(threshold: float = Query(0.7, ge=0.0, le=1.0)):
    """Documents a human should check: low classifier confidence and not
    yet corrected. Feeds the step-through review UI."""
    docs = [d for d in store.list_documents(limit=1000)
            if d["kind"] == "document" and not d["corrected"]
            and (d["confidence"] is None or d["confidence"] < threshold)]
    docs.sort(key=lambda d: d["confidence"] or 0)
    return {"threshold": threshold, "queue": docs}


@router.patch("/{doc_id}/labels")
def patch_labels(doc_id: str, patch: LabelPatch,
                 user: dict = auth.Officer):
    """Fix a wrong classification (human-in-the-loop).

    Updates the store AND every indexed chunk's metadata, so department /
    doc_type search filters immediately reflect the correction.
    """
    if patch.department is None and patch.doc_type is None:
        raise HTTPException(status_code=422,
                            detail="nothing to update — send department "
                                   "and/or doc_type")
    if patch.department and patch.department not in settings.departments:
        raise HTTPException(status_code=422,
                            detail=f"unknown department {patch.department!r}")
    if patch.doc_type and patch.doc_type not in settings.doc_types:
        raise HTTPException(status_code=422,
                            detail=f"unknown doc_type {patch.doc_type!r}")

    doc = store.update_labels(doc_id, patch.department, patch.doc_type)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")

    from app.pipeline import embed
    updates = {}
    if patch.department:
        updates["department"] = patch.department
    if patch.doc_type:
        updates["doc_type"] = patch.doc_type
    embed.update_doc_metadata(doc_id, updates)
    auth.audit(user["username"], "labels_fixed", f"{doc_id}: {updates}")
    return doc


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
