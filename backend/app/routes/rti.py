"""RTI (Right to Information) response helper.

KMRL is a public authority under the RTI Act 2005 — information requests
carry a statutory 30-day clock. This endpoint takes the citizen's request,
pulls the relevant documents from the archive, and drafts a response
skeleton with citations for the Public Information Officer to edit. The
draft never leaves the machine, and the officer stays in charge: this is a
starting point, not an auto-reply.
"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import auth, store
from app.pipeline import rank
from app.pipeline.llm import chat

router = APIRouter(prefix="/rti", tags=["rti"])

_SYSTEM = (
    "You draft replies for KMRL's Public Information Officer under the RTI "
    "Act 2005. Using ONLY the numbered context passages, draft a formal, "
    "point-wise response to the citizen's request. Structure: (1) restate "
    "each part of the request, (2) provide the information found, citing "
    "passages as [n], (3) where the archive holds nothing relevant, state "
    "that the information is not available in the searched records. Formal "
    "register, no invented facts, no legal advice."
)


class RTIRequest(BaseModel):
    request_text: str = Field(..., min_length=10, max_length=2000)
    k: int = Field(8, ge=2, le=12)


@router.post("/draft")
def draft_response(req: RTIRequest, user: dict = auth.Officer):
    hits = rank.retrieve(req.request_text, k=req.k)
    sources, doc_no, blocks = [], {}, []
    for hit in hits:
        meta = hit["metadata"]
        d_id = meta.get("doc_id", "?")
        if d_id not in doc_no:
            doc_no[d_id] = len(doc_no) + 1
            rec = store.get_document(d_id) or {}
            sources.append({"n": doc_no[d_id], "doc_id": d_id,
                            "filename": meta.get("filename") or
                            rec.get("filename"),
                            "department": meta.get("department"),
                            "doc_type": meta.get("doc_type")})
        blocks.append(f"[{doc_no[d_id]}] {hit['text']}")

    if not blocks:
        return {"draft": None, "sources": [],
                "note": "no relevant records found in the archive"}

    draft = chat("Context passages:\n\n" + "\n\n".join(blocks) +
                 f"\n\nRTI request:\n{req.request_text}\n\nDraft response:",
                 system=_SYSTEM, temperature=0.1)
    auth.audit(user["username"], "rti_draft", req.request_text[:120])
    return {"draft": draft, "sources": sources}
