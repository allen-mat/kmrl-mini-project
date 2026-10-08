"""RTI (Right to Information) response helper.

KMRL is a public authority under the RTI Act 2005 — information requests
carry a statutory 30-day clock. This endpoint takes the citizen's request,
pulls the relevant documents from the archive, and drafts a response
skeleton with citations for the Public Information Officer to edit. The
draft never leaves the machine, and the officer stays in charge: this is a
starting point, not an auto-reply.
"""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import activity, auth, store
from app.config import settings
from app.pipeline import process, rank
from app.pipeline.llm import chat, chat_stream, strip_fences
from app.routes.ask import effect_notes, reference_notes, today

router = APIRouter(prefix="/rti", tags=["rti"])
log = activity.get_logger("rti")

# Passages the reranker scores as irrelevant only add reading time (the
# model reads ~170 tokens/s before writing a word). RTI requests usually
# have several parts, so four passages always stay — Ask keeps two.
_MIN_PASSAGES = 4
_MIN_SCORE = 0.02

_SYSTEM = (
    "You draft replies for KMRL's Public Information Officer under the RTI "
    "Act 2005. Using ONLY the numbered context passages, draft a formal, "
    "point-wise response to the citizen's request. Structure: (1) restate "
    "each part of the request, (2) provide the information found, citing "
    "passages by number as [1], [2], (3) where the archive holds nothing "
    "relevant, state that the information is not available in the "
    "searched records. Formal register, no invented facts, no legal advice."
)


def _system() -> str:
    """The RTI system prompt with today's date and what it means.

    A general instruction to "use today's date" was not enough: the draft
    still called a 45-day rule effective 1 November the current position on
    8 October. A worked example (deliberately not from the archive) fixes it.
    """
    return (_SYSTEM + f" Today is {today()}. An RTI reply states the "
            "position as of today: when a passage changes something with "
            "effect from a later date, the current position is the one "
            "before the change, and the change is reported with its "
            "effective date. Example: on 10 February, an order saying 'the "
            "fee shall be Rs. 20 instead of the present Rs. 15 with effect "
            "from 1 March' means the current fee is Rs. 15, rising to Rs. 20 "
            "from 1 March. A change whose date has already passed is the "
            "current position.")


class RTIRequest(BaseModel):
    request_text: str = Field(..., min_length=10, max_length=2000)
    k: int = Field(6, ge=2, le=12)   # 8 read ~2,700 tokens: ~15 s before a word


@router.post("/draft")
def draft_response(req: RTIRequest, user: dict = auth.Officer):
    with process.interactive():          # background summaries step aside
        return _draft(req, user)


def _context(req: RTIRequest) -> tuple[list[dict], list[str]]:
    hits = rank.retrieve(req.request_text, k=req.k)
    if settings.reranker_model:
        hits = [h for i, h in enumerate(hits)
                if i < _MIN_PASSAGES or h["score"] >= _MIN_SCORE]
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
        note = effect_notes(hit["text"])
        ref = reference_notes(hit["text"], (store.get_document(d_id) or {})
                              .get("markdown") or "")
        blocks.append(f"[{doc_no[d_id]}] {hit['text']}"
                      + (f"\n(Date check: {note})" if note else "")
                      + (f"\n(Reference check: {ref}.)" if ref else ""))
    return sources, blocks


def _prompt(req: RTIRequest, blocks: list[str]) -> str:
    return ("Context passages:\n\n" + "\n\n".join(blocks) +
            f"\n\nToday's date: {today()}\n\nRTI request:\n"
            f"{req.request_text}\n\nDraft response:")


_NOTHING = "no relevant records found in the archive"


def _draft(req: RTIRequest, user: dict) -> dict:
    sources, blocks = _context(req)
    if not blocks:
        return {"draft": None, "sources": [], "note": _NOTHING}

    draft = chat(_prompt(req, blocks), system=_system(), temperature=0.1)
    draft = strip_fences(draft)
    auth.audit(user["username"], "rti_draft", req.request_text[:120])
    return {"draft": draft, "sources": sources}


@router.post("/stream")
def draft_stream(req: RTIRequest, user: dict = auth.Officer):
    """SSE, like /ask/stream: `sources`, then `token`s, then `done`. A full
    reply is ~700 tokens — half a minute at ~20 tokens/s — so the officer
    watches it being written instead of waiting on a spinner."""
    def ev(obj):
        return f"data: {json.dumps(obj)}\n\n"

    def gen():
        busy = process.interactive()
        busy.__enter__()
        try:
            sources, blocks = _context(req)
            yield ev({"type": "sources", "sources": sources})
            if not blocks:
                yield ev({"type": "done", "note": _NOTHING})
                return
            for delta in chat_stream(_prompt(req, blocks), system=_system(),
                                     temperature=0.1):
                yield ev({"type": "token", "text": delta})
            auth.audit(user["username"], "rti_draft", req.request_text[:120])
            yield ev({"type": "done"})
        except Exception as e:
            log.error("RTI draft failed: %s", e)
            yield ev({"type": "error", "detail": str(e)})
        finally:
            busy.__exit__()

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
