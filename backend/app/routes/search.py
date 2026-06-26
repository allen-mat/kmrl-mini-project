"""Semantic search across the indexed archive."""
from fastapi import APIRouter, Query

from app.pipeline import embed

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(q: str = Query(..., description="natural-language query"),
           k: int = Query(5, ge=1, le=20)):
    """Return top-k matching chunks with their document metadata."""
    return {"query": q, "results": embed.search(q, k=k)}
