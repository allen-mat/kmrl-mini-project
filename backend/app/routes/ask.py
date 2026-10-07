"""Ask the archive: multi-turn, streaming, retrieval-augmented Q&A.

Search finds chunks; this endpoint synthesizes an answer *from those chunks
only*, with numbered citations. Conversations persist per user, follow-up
questions are condensed against the thread history before retrieval, and
/ask/stream sends the answer token-by-token (SSE) so a 7B local model feels
responsive. Retrieval and generation both happen on this machine.
"""
import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import activity, auth, chatstore, store
from app.config import settings
from app.pipeline import embed, process, rank
from app.pipeline.llm import chat, chat_stream

router = APIRouter(prefix="/ask", tags=["ask"])
log = activity.get_logger("ask")

_SYSTEM = (
    "You are an assistant answering questions about KMRL's internal document "
    "archive. Answer ONLY from the numbered context passages provided. Each "
    "passage is labeled with its source document's filename and metadata — "
    "use them: a person, project, or reference named in a filename or "
    "subject line identifies whose/what document the passage is from. Cite "
    "passages inline as [1], [2] etc. after the claims they support. If the "
    "context does not contain the answer, say so plainly — never invent "
    "facts, figures, or document names. Be concise: a short paragraph, or a "
    "few bullet points for list-like answers."
)

_CONDENSE = (
    "Rewrite the user's follow-up as ONE standalone search query that keeps "
    "every name, reference number, and constraint from the conversation. "
    "Output only the rewritten query, nothing else."
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    conversation_id: str | None = None
    department: str | None = None
    doc_type: str | None = None
    k: int = Field(6, ge=1, le=12)


def _standalone_question(question: str, history: list[dict]) -> str:
    """Condense a follow-up against the thread so retrieval sees full intent."""
    if not history:
        return question
    turns = "\n".join(f"{m['role']}: {m['content'][:400]}"
                      for m in history[-6:])
    try:
        rewritten = chat(f"Conversation so far:\n{turns}\n\n"
                         f"Follow-up: {question}",
                         system=_CONDENSE, temperature=0.0).strip()
        if rewritten:
            log.info("Follow-up rewritten for search: “%s”", rewritten[:160])
        return rewritten or question
    except Exception as e:
        log.warning("Could not condense the follow-up (%s); searching with "
                    "it as asked", e)
        return question


# Context pruning. The model reads every passage before its first token, at
# ~140 tokens/s on the 16 GB Air, so a passage the cross-encoder scores as
# irrelevant (most score ~0.000) costs seconds of waiting and can only
# distract the answer. Keep the best few regardless; drop the rest below
# this score. On the search eval no target document fell below it.
_MIN_PASSAGES = 3
_MIN_SCORE = 0.02


def _prune(hits: list[dict]) -> list[dict]:
    if not settings.reranker_model:
        return hits                 # blended scores aren't calibrated for it
    kept = [h for i, h in enumerate(hits)
            if i < _MIN_PASSAGES or h["score"] >= _MIN_SCORE]
    if len(kept) < len(hits):
        log.info("Context: %d passage%s, dropped %d the reranker scored as "
                 "irrelevant", len(kept), "" if len(kept) == 1 else "s",
                 len(hits) - len(kept))
    return kept


def _gather(query: str, req: AskRequest):
    """Retrieve chunks and shape (sources, context blocks)."""
    hits = _prune(rank.retrieve(query, k=req.k, department=req.department,
                                doc_type=req.doc_type))
    sources, doc_no, blocks = [], {}, []
    for hit in hits:
        meta = hit["metadata"]
        d_id = meta.get("doc_id", "?")
        if d_id not in doc_no:
            doc_no[d_id] = len(doc_no) + 1
            rec = store.get_document_summary(d_id) or {}
            sources.append({
                "n": doc_no[d_id],
                "doc_id": d_id,
                "filename": meta.get("filename") or rec.get("filename"),
                "department": meta.get("department"),
                "doc_type": meta.get("doc_type"),
                "summary": rec.get("summary"),
                "snippet": embed.strip_header(hit["text"])[:280],
            })
        fname = meta.get("filename") or "unknown file"
        label = f"{fname} — {meta.get('department')}/{meta.get('doc_type')}"
        if meta.get("subject"):
            label += f" — {meta['subject']}"
        blocks.append(f"[{doc_no[d_id]}] (from {label})\n{hit['text']}")
    return sources, blocks


def _prompt(question: str, blocks: list[str], history: list[dict]) -> str:
    parts = []
    if history:
        turns = "\n".join(f"{m['role']}: {m['content'][:300]}"
                          for m in history[-4:])
        parts.append(f"Conversation so far (for tone/continuity):\n{turns}")
    parts.append("Context passages:\n\n" + "\n\n".join(blocks))
    parts.append(f"Question: {question}\n\nAnswer (with [n] citations):")
    return "\n\n".join(parts)


def _thread(req: AskRequest, user: dict):
    """Resolve (conversation, history) — creating the thread if new."""
    if req.conversation_id:
        conv = chatstore.get_conversation(req.conversation_id,
                                          user["username"])
        if conv is None:
            raise HTTPException(status_code=404,
                                detail="conversation not found")
        return conv, chatstore.get_messages(conv["id"])
    return chatstore.create_conversation(user["username"], req.question), []


@router.post("")
def ask(req: AskRequest, user: dict = auth.Viewer):
    """One-shot answer (kept for scripts/tests; the UI uses /ask/stream)."""
    conv, history = _thread(req, user)
    with process.interactive():
        return _ask_once(req, conv, history)


def _ask_once(req: AskRequest, conv: dict, history: list[dict]) -> dict:
    query = _standalone_question(req.question, history)
    sources, blocks = _gather(query, req)
    if not blocks:
        return {"answer": None, "sources": [], "conversation_id": conv["id"],
                "note": "nothing indexed matches — upload documents first"}
    answer = chat(_prompt(req.question, blocks, history),
                  system=_SYSTEM, temperature=0.1)
    chatstore.add_message(conv["id"], "user", req.question)
    chatstore.add_message(conv["id"], "assistant", answer, sources)
    return {"answer": answer, "sources": sources,
            "conversation_id": conv["id"], "retrieval_query": query}


@router.post("/stream")
def ask_stream(req: AskRequest, user: dict = auth.Viewer):
    """SSE: `sources` event, then `token` events, then `done`."""
    conv, history = _thread(req, user)

    def gen():
        def ev(obj):
            return f"data: {json.dumps(obj)}\n\n"

        t0 = time.perf_counter()
        log.info("%s asks: “%s”", user["username"], req.question[:160])
        busy = process.interactive()
        busy.__enter__()        # queued summaries wait until this answer ends
        try:
            query = _standalone_question(req.question, history)
            sources, blocks = _gather(query, req)
            yield ev({"type": "sources", "sources": sources,
                      "conversation_id": conv["id"],
                      "retrieval_query": query})
            if not blocks:
                yield ev({"type": "token",
                          "text": "Nothing indexed matches this question — "
                                  "upload documents first."})
                yield ev({"type": "done", "conversation_id": conv["id"]})
                return
            parts = []
            for delta in chat_stream(_prompt(req.question, blocks, history),
                                     system=_SYSTEM, temperature=0.1):
                parts.append(delta)
                yield ev({"type": "token", "text": delta})
            answer = "".join(parts)
            chatstore.add_message(conv["id"], "user", req.question)
            chatstore.add_message(conv["id"], "assistant", answer, sources)
            log.info("Answered from %d source%s in %.1fs", len(sources),
                     "" if len(sources) == 1 else "s",
                     time.perf_counter() - t0,
                     extra={"ms": (time.perf_counter() - t0) * 1000})
            yield ev({"type": "done", "conversation_id": conv["id"]})
        except Exception as e:  # surface failures to the client, not a hang
            log.error("Ask failed: %s", e)
            yield ev({"type": "error", "detail": str(e)})
        finally:
            busy.__exit__()

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@router.get("/conversations")
def conversations(user: dict = auth.Viewer):
    return {"conversations": chatstore.list_conversations(user["username"])}


@router.get("/conversations/{conv_id}")
def conversation_messages(conv_id: str, user: dict = auth.Viewer):
    conv = chatstore.get_conversation(conv_id, user["username"])
    if conv is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    return {**conv, "messages": chatstore.get_messages(conv_id)}


@router.delete("/conversations/{conv_id}")
def delete_conversation(conv_id: str, user: dict = auth.Viewer):
    if not chatstore.delete_conversation(conv_id, user["username"]):
        raise HTTPException(status_code=404, detail="conversation not found")
    return {"deleted": conv_id}
