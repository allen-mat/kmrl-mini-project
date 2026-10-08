"""Semantic search across the indexed archive."""
import time

from fastapi import APIRouter, HTTPException, Query

from app import store
from app.pipeline import embed, rank

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(q: str = Query(..., description="natural-language query"),
           k: int = Query(8, ge=1, le=20),
           department: str | None = Query(None),
           doc_type: str | None = Query(None)):
    """Top-k matching chunks, grouped per document with its stored record.

    Goes through the full hybrid ranker (vector ∪ BM25 + rerank) — the same
    retrieval /ask uses — not raw vector search. `score` is 0-1,
    higher = better.
    """
    if not q.strip():
        raise HTTPException(status_code=422, detail="Type something to search for")
    t0 = time.perf_counter()
    hits = rank.retrieve(q, k=k, department=department, doc_type=doc_type)

    docs: dict[str, dict] = {}
    for hit in hits:
        doc_id = hit["metadata"].get("doc_id", "?")
        entry = docs.setdefault(doc_id, {
            "doc_id": doc_id,
            "filename": hit["metadata"].get("filename"),
            "department": hit["metadata"].get("department"),
            "doc_type": hit["metadata"].get("doc_type"),
            "best_score": None,
            "snippets": [],
        })
        score = round(rank.match_percent(hit), 4)
        weak = hit["score"] < rank.WEAK_SCORE and "logit" in hit
        entry["snippets"].append({
            "text": embed.strip_header(hit["text"])[:500], "score": score,
        })
        if entry["best_score"] is None or score > entry["best_score"]:
            entry["best_score"] = score
            entry["weak"] = weak

    # attach summaries from the document store where we have them
    for doc_id, entry in docs.items():
        record = store.get_document_summary(doc_id)
        if record:
            entry["summary"] = record["summary"]
            entry["subject"] = record["subject"]
            entry["date"] = record["date"]

    results = sorted(docs.values(), key=lambda d: -(d["best_score"] or 0))
    # Retrieval always returns its top k, even for a query the archive knows
    # nothing about ("cricket world cup final score" listed six documents
    # at 0%). Say so instead of presenting them as results.
    return {"query": q, "results": results, "chunks_searched": len(hits),
            "weak_only": bool(results) and all(d.get("weak")
                                               for d in results),
            "took_ms": round((time.perf_counter() - t0) * 1000)}
