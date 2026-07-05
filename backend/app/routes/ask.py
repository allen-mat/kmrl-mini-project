"""Ask the archive: retrieval-augmented Q&A over indexed documents.

Search finds chunks; this endpoint goes one step further and has the local
LLM synthesize an answer *from those chunks only*, with numbered citations
back to the source documents. Same privacy story as everything else here —
retrieval and generation both happen on this machine.
"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import store
from app.pipeline import embed
from app.pipeline.llm import chat

router = APIRouter(prefix="/ask", tags=["ask"])

_SYSTEM = (
    "You are an assistant answering questions about KMRL's internal document "
    "archive. Answer ONLY from the numbered context passages provided. Cite "
    "passages inline as [1], [2] etc. after the claims they support. If the "
    "context does not contain the answer, say so plainly — never invent "
    "facts, figures, or document names. Be concise: a short paragraph, or a "
    "few bullet points for list-like answers."
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    department: str | None = None
    doc_type: str | None = None
    k: int = Field(6, ge=1, le=12)


@router.post("")
def ask(req: AskRequest):
    """Answer a natural-language question with citations into the archive."""
    hits = embed.search(req.question, k=req.k,
                        department=req.department, doc_type=req.doc_type)
    if not hits:
        return {"answer": None, "sources": [],
                "note": "nothing indexed matches — upload documents first"}

    # One source entry per document (chunks from the same doc share a number),
    # so citations map to things a human can actually open.
    sources: list[dict] = []
    doc_no: dict[str, int] = {}
    blocks: list[str] = []
    for hit in hits:
        meta = hit["metadata"]
        d_id = meta.get("doc_id", "?")
        if d_id not in doc_no:
            doc_no[d_id] = len(doc_no) + 1
            rec = store.get_document(d_id) or {}
            sources.append({
                "n": doc_no[d_id],
                "doc_id": d_id,
                "filename": meta.get("filename") or rec.get("filename"),
                "department": meta.get("department"),
                "doc_type": meta.get("doc_type"),
                "snippet": hit["text"][:280],
            })
        blocks.append(f"[{doc_no[d_id]}] ({meta.get('department')}/"
                      f"{meta.get('doc_type')}) {hit['text']}")

    prompt = (
        "Context passages:\n\n" + "\n\n".join(blocks) +
        f"\n\nQuestion: {req.question}\n\nAnswer (with [n] citations):"
    )
    answer = chat(prompt, system=_SYSTEM, temperature=0.1)
    return {"answer": answer, "sources": sources,
            "chunks_used": len(hits)}
