"""Ask the archive: multi-turn, streaming, retrieval-augmented Q&A.

Search finds chunks; this endpoint synthesizes an answer *from those chunks
only*, with numbered citations. Conversations persist per user, follow-up
questions are condensed against the thread history before retrieval, and
/ask/stream sends the answer token-by-token (SSE) so a 7B local model feels
responsive. Retrieval and generation both happen on this machine.
"""
import json
import os
import re
import tempfile
import time
from datetime import date

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import activity, auth, chatstore, store
from app.config import settings
from app.pipeline import embed, process, rank, transcribe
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
    "few bullet points for list-like answers. Today's date is given with "
    "the question: when a passage sets an effective date, deadline or "
    "validity period that matters to the question, compare it with today. "
    "Lead with what applies TODAY; a change whose effective date is still "
    "ahead is not the current position — state it second, with its date. "
    "Don't comment on dates the question doesn't turn on. "
    "When the question asks for a count, total, ranking or comparison "
    "across many items, and the passages may not cover all of them, "
    "answer from what they show and say plainly that it covers only those "
    "passages, not the whole document. "
    "If a passage says the information asked for is in an annexure, "
    "schedule or another document (\"details given in Annexure 1\") that "
    "is not among the passages, say so and name it, rather than only "
    "saying it isn't mentioned."
)

_CONDENSE = (
    "Rewrite the user's follow-up as ONE standalone search query. Take the "
    "subject from the user's earlier questions and replace every pronoun or "
    "vague reference (it, that, this, they, those, the same, there) with "
    "it. Keep names, reference numbers and constraints the user gave. Do "
    "NOT copy details that appear only in the assistant's answers — they "
    "narrow the search to what was already found. Example — user asked "
    "\"What were the HVAC problems on the trains?\"; follow-up \"Which "
    "trainsets were worst affected?\" -> \"Which trainsets were worst "
    "affected by HVAC problems?\". Output only the rewritten query."
)

# Words that mean a follow-up leans on the conversation for its subject.
_ANAPHORA = re.compile(r"\b(it|its|that|this|these|those|they|them|their|"
                       r"there|same|above|previous|earlier|he|she|him|her)\b",
                       re.I)


class AskRequest(BaseModel):
    # 2,000: a spoken question (up to whisper_max_seconds) runs well past
    # the 500 this used to allow, and was refused after it was transcribed.
    question: str = Field(..., min_length=3, max_length=2000)
    conversation_id: str | None = None
    department: str | None = None
    doc_type: str | None = None
    k: int = Field(6, ge=1, le=12)


def today() -> str:
    """Today's date as the model should read it, e.g. "8 October 2026".

    The model has no clock: without this it treats a circular dated 2 Oct
    that takes effect on 1 Nov as already in force.
    """
    d = date.today()
    return f"{d.day} {d.strftime('%B %Y')} ({d.isoformat()})"


_EFFECT = re.compile(
    r"(with effect from|w\.?\s?e\.?\s?f\.?|effective (?:from|on)|comes? into "
    r"(?:force|effect) (?:on|from)|takes? effect (?:on|from)|will apply "
    r"from|from)\s*(\d{1,2})(?:st|nd|rd|th)?\s*([A-Za-z]{3,9})[,\s]+(\d{4})",
    re.I)


def effect_notes(text: str) -> str:
    """A note for each change in `text` that takes effect after today.

    qwen3:8b, told today's date, still called "45 days instead of the
    present 30 days with effect from 1 November" the current rule on 8
    October. Spelling out per passage which dates are still ahead fixes
    that without the model doing date arithmetic.
    """
    from app.pipeline.classify import _MONTHS

    notes, today_ = [], date.today()
    for m in _EFFECT.finditer(text):
        day, month, year = int(m.group(2)), m.group(3).lower(), int(m.group(4))
        idx = next((i for i, name in enumerate(_MONTHS)
                    if month.startswith(name[:3])), None)
        if idx is None:
            continue
        try:
            when = date(year, idx + 1, day)
        except ValueError:
            continue
        if when > today_:
            notes.append(f"{m.group(0).strip()} is AFTER today: that change "
                         "is not yet in force; what applies today is the "
                         "position before it.")
    return " ".join(dict.fromkeys(notes))


_REF_TO = re.compile(
    r"\b(annexure|annex|schedule|appendix|exhibit|enclosure)\s*[-–:]?\s*"
    r"(\d+|[IVX]+|[A-Z])\b", re.I)


def reference_notes(text: str, full_doc: str) -> str:
    """Notes for annexures/schedules a passage points to that the document's
    text doesn't contain.

    Asked for the rent in an agreement whose passage says "details given in
    Annexure 1", the model only said the rent wasn't mentioned, though told
    to name the annexure. An annexure counts as present when the document
    has a heading line for it.
    """
    notes = []
    for m in _REF_TO.finditer(text):
        label, num = m.group(1), m.group(2)
        # its own heading: a line holding just the label, or the label and a
        # title ("Annexure 1: List of services") — not a wrapped sentence
        # that happens to start with it ("Annexure 1 for the purpose of…")
        heading = re.compile(
            r"(?im)^[#*\s]*%s\s*[-–:]?\s*%s\s*(?:[:\-–.]\s*[A-Z][^\n]{0,80})?"
            r"[\s*]*$" % (re.escape(label), re.escape(num)))
        if not heading.search(full_doc):
            notes.append(f"this passage refers to {label.title()} {num}, which "
                         "is not part of this document's text in the archive")
    return "; ".join(dict.fromkeys(notes))


def _standalone_question(question: str, history: list[dict]) -> str:
    """Condense a follow-up against the thread so retrieval sees full intent.

    If the model hands the follow-up back unchanged while it still leans on
    the conversation ("did that show up…"), the search would run on a
    question with no subject. Then the previous question is searched along
    with it, so the subject is at least in the query.
    """
    if not history:
        return question
    # the assistant's turns only as a hint of topic, so their specifics
    # don't leak into the query
    turns = "\n".join(
        f"{m['role']}: {m['content'][:400 if m['role'] == 'user' else 150]}"
        for m in history[-6:])
    try:
        rewritten = chat(f"Conversation so far:\n{turns}\n\n"
                         f"Follow-up: {question}",
                         system=_CONDENSE, temperature=0.0).strip()
    except Exception as e:
        log.warning("Could not condense the follow-up (%s); searching with "
                    "it as asked", e)
        rewritten = ""
    rewritten = rewritten.strip().strip('"').strip()
    unchanged = (not rewritten
                 or _norm(rewritten) == _norm(question))
    if unchanged and _ANAPHORA.search(question):
        prev = next((m["content"] for m in reversed(history)
                     if m["role"] == "user"), "")
        rewritten = f"{prev} {question}".strip()
    if rewritten and rewritten != question:
        log.info("Follow-up rewritten for search: “%s”", rewritten[:160])
    return rewritten or question


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()


# Context pruning. The model reads every passage before its first token, at
# ~140 tokens/s on the 16 GB Air, so a passage the cross-encoder scores as
# irrelevant (most score ~0.000) costs seconds of waiting and can only
# distract the answer. Keep the best two regardless; drop the rest below
# this score. On the search eval no target document fell below it. (Three
# were kept until 2026-10-08; the third, below the cut, cost ~2 s of
# reading on every answer.)
_MIN_PASSAGES = 2
_MIN_SCORE = 0.02


# Questions that count, rank or total across many items. When the best
# document is longer than the two passages a question normally gets from
# it, it gets more of them, nothing pruned, and the answer ends with a note
# saying how much of the document was read — the model alone was told to
# add that caveat and did not (it called 8 of 25 audited stations "the
# stations covered").
_AGGREGATE = re.compile(
    r"\b(how many|how much in total|total|most|least|highest|lowest|"
    r"largest|smallest|maximum|minimum|every|all the|list all|compare|"
    r"rank|count|average)\b", re.I)
_AGG_K, _AGG_PER_DOC = 6, 5
# Only documents too long to be summarised in a couple of passages: a short
# report usually states its own totals ("23 HVAC failures"), and widening
# there tripled the prompt (3,189 tokens, 24 s) for no better answer. The
# cap on passages also keeps the prompt well inside the 4,096-token context.
_AGG_MIN_DOC_PASSAGES = 12


def _is_aggregate(question: str) -> bool:
    return bool(_AGGREGATE.search(question))


def _merge(*lists: list[dict], k: int, per_doc: int = 2) -> list[dict]:
    """Union of several retrievals: best score per passage, then the same
    per-document cap as rank.retrieve."""
    best: dict[str, dict] = {}
    for hits in lists:
        for h in hits:
            if h["id"] not in best or h["score"] > best[h["id"]]["score"]:
                best[h["id"]] = h
    out, seen = [], {}
    for h in sorted(best.values(), key=lambda h: -h["score"]):
        d = h["metadata"].get("doc_id")
        if seen.get(d, 0) < per_doc:
            seen[d] = seen.get(d, 0) + 1
            out.append(h)
    return out[:k]


# "When is X due, and who are the parties?" — the second part's passage
# usually ranks third or lower, below the cut, so two-part questions keep
# four passages.
_MULTI_PART = re.compile(r"(\?.+\?)|(,?\s+and\s+(who|what|when|where|which|"
                         r"how|why|is|are|does|do)\b)", re.I)


# "Who signed the near-miss report?" The signature is the last few lines of
# a document — the tail of its last chunk — and the reranker reads only the
# first 256 tokens of a passage, so the signer never reached the model and
# it answered "the Safety Division". For these questions each cited
# document also brings its closing lines.
_SIGNER = re.compile(
    r"\b(who (signed|issued|wrote|authored|approved|prepared|sent|sign)"
    r"|signed by|signator(y|ies)|issued by|approved by|author)\b", re.I)
_CLOSING_CHARS = 350


def _closing_lines(doc_id: str) -> str:
    text = _doc_text(doc_id).strip()
    if not text:
        return ""
    tail = text[-_CLOSING_CHARS:]
    return tail[tail.find("\n") + 1:] if "\n" in tail[:120] else tail


def _prune(hits: list[dict], keep_all: bool = False,
           question: str = "") -> list[dict]:
    if not settings.reranker_model or keep_all:
        return hits                 # blended scores aren't calibrated for it
    floor = 4 if _MULTI_PART.search(question) else _MIN_PASSAGES
    kept = [h for i, h in enumerate(hits)
            if i < floor or h["score"] >= _MIN_SCORE]
    if len(kept) < len(hits):
        log.info("Context: %d passage%s, dropped %d the reranker scored as "
                 "irrelevant", len(kept), "" if len(kept) == 1 else "s",
                 len(hits) - len(kept))
    return kept


def _gather(query: str, req: AskRequest, history: list[dict] | None = None):
    """Retrieve chunks and shape (sources, context blocks, coverage note)."""
    filters = {"department": req.department, "doc_type": req.doc_type}
    hits = rank.retrieve(query, k=req.k, **filters)
    if history:
        # A rewritten follow-up can over-narrow ("…worst affected by
        # compressor contactor burnout") and miss the passage the thread is
        # about; searching the previous question with it as well keeps it.
        prev = next((m["content"] for m in reversed(history)
                     if m["role"] == "user"), "")
        if prev:
            hits = _merge(hits, rank.retrieve(f"{prev} {req.question}",
                                              k=req.k, **filters), k=req.k)
    coverage, wide = None, False
    if hits and _is_aggregate(req.question):
        top = hits[0]["metadata"].get("doc_id")
        total = (store.get_document_summary(top) or {}).get("chunks") or 0
        if total > _AGG_MIN_DOC_PASSAGES:
            log.info("Counting/comparison question over a %d-passage "
                     "document: reading up to %d of its passages", total,
                     _AGG_PER_DOC)
            hits = rank.retrieve(query, k=_AGG_K, max_per_doc=_AGG_PER_DOC,
                                 **filters)
            wide = True
            n = sum(1 for h in hits if h["metadata"].get("doc_id") == top)
            if n < total:
                coverage = {"read": n, "total": total,
                            "filename": hits[0]["metadata"].get("filename")}
    hits = _prune(hits, keep_all=wide, question=req.question)
    sources, doc_no, blocks = [], {}, []
    missing_refs: list[str] = []
    summarised: set[str] = set()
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
        # the first passage from each document also carries the document's
        # summary: who the parties are, who signed, the dates and amounts.
        # Retrieval matches the question's wording, so "who are the two
        # parties?" fetched clauses that say "the second party shall…" and
        # never the noisy stamp-paper page that names them; the summary does.
        summary = ""
        if d_id not in summarised:
            summarised.add(d_id)
            rec = store.get_document_summary(d_id) or {}
            if rec.get("summary"):
                summary = f"\n(Summary of this document: {rec['summary']})"
            if _SIGNER.search(req.question):
                closing = _closing_lines(d_id)
                if closing and closing not in hit["text"]:
                    summary += ("\n(End of this document, where it is "
                                f"signed:\n{closing})")
        note = effect_notes(hit["text"])
        ref = reference_notes(hit["text"], _doc_text(d_id))
        if ref:
            missing_refs.append(ref)
        blocks.append(f"[{doc_no[d_id]}] (from {label})\n{hit['text']}"
                      + summary
                      + (f"\n(Date check: {note})" if note else "")
                      + (f"\n(Reference check: {ref}.)" if ref else ""))
    if coverage:
        # no numbers here: given "5 of the 161 passages" the model reported
        # "at least 161 stations"
        blocks.append(f"(Only part of {coverage['filename']} is shown above; "
                      "the document continues beyond these passages.)")
    if coverage is None and missing_refs:
        coverage = {"refs": missing_refs}
    elif coverage is not None and missing_refs:
        coverage["refs"] = missing_refs
    return sources, blocks, coverage


def _doc_text(doc_id: str) -> str:
    rec = store.get_document(doc_id) or {}
    return rec.get("markdown") or ""


_NOT_FOUND = re.compile(
    r"not (explicitly )?(mentioned|specified|stated|provided|given|included|"
    r"available)|does not (specify|mention|state|provide|include|say)|"
    r"no (information|mention|details)", re.I)


def _coverage_note(coverage: dict | None, answer: str = "") -> str:
    """Notes the system adds to an answer itself, rather than trusting the
    model to: how much of a long document was read, and — when the answer
    found nothing — an annexure the passages point to that the archive
    doesn't hold (the model, though told to, didn't mention it)."""
    if not coverage:
        return ""
    out = ""
    if "read" in coverage:
        out += (f"\n\n*Based on {coverage['read']} of the {coverage['total']} "
                f"passages in {coverage['filename']}; a complete count or "
                "ranking needs the whole document.*")
    refs = coverage.get("refs")
    if refs and _NOT_FOUND.search(answer):
        labels = sorted({m.group(0).title() for r in refs
                         for m in _REF_TO.finditer(r)})
        out += (f"\n\n*The document says these details are in "
                f"{' and '.join(labels)}, which is not part of the copy in the "
                "archive. Upload the full document, including the annexure, to "
                "get an answer.*")
    return out


def _prompt(question: str, blocks: list[str], history: list[dict]) -> str:
    """Passages first, then the conversation, then today's date and the
    question.

    The order is for Ollama's prompt cache: a prompt that starts the way the
    previous one did is read at ~4,000 tokens/s instead of ~165 (measured on
    the Air: 931 tokens, 5.8 s cold vs 0.2 s cached). A follow-up usually
    retrieves the same passages, so with them first the whole context is
    already cached; with the conversation first, every new turn changed the
    start of the prompt and the passages were read again from scratch.
    """
    parts = ["Context passages:\n\n" + "\n\n".join(blocks)]
    if history:
        turns = "\n".join(f"{m['role']}: {m['content'][:300]}"
                          for m in history[-4:])
        parts.append(f"Conversation so far (for tone/continuity):\n{turns}")
    dated = _TIME_WORDS.search(question) or any("Date check:" in b
                                                 for b in blocks)
    parts.append((f"Today's date: {today()}\n\n" if dated else "")
                 + f"Question: {question}\n\nAnswer (with [n] citations):")
    return "\n\n".join(parts)


# Today's date goes into the prompt only when the answer can turn on it: the
# question asks about the present, or a passage changes something on a date
# still ahead. Given it always, the model remarked on the date unprompted
# (an Onam timing from September "is in force as of today").
_TIME_WORDS = re.compile(
    r"\b(now|current|currently|today|todays|present|presently|still|yet|"
    r"upcoming|latest|in force|as of|at the moment|these days|next|due|"
    r"deadline|expire|valid)\b", re.I)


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
    sources, blocks, coverage = _gather(query, req, history)
    if not blocks:
        return {"answer": None, "sources": [], "conversation_id": conv["id"],
                "note": "nothing indexed matches — upload documents first"}
    answer = chat(_prompt(req.question, blocks, history),
                  system=_SYSTEM, temperature=0.1)
    answer += _coverage_note(coverage, answer)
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
        parts: list[str] = []
        finished = False
        try:
            query = _standalone_question(req.question, history)
            sources, blocks, coverage = _gather(query, req, history)
            yield ev({"type": "sources", "sources": sources,
                      "conversation_id": conv["id"],
                      "retrieval_query": query})
            if not blocks:
                yield ev({"type": "token",
                          "text": "Nothing indexed matches this question — "
                                  "upload documents first."})
                yield ev({"type": "done", "conversation_id": conv["id"]})
                return
            for delta in chat_stream(_prompt(req.question, blocks, history),
                                     system=_SYSTEM, temperature=0.1):
                parts.append(delta)
                yield ev({"type": "token", "text": delta})
            note = _coverage_note(coverage, "".join(parts))
            if note:
                parts.append(note)
                yield ev({"type": "token", "text": note})
            answer = "".join(parts)
            chatstore.add_message(conv["id"], "user", req.question)
            chatstore.add_message(conv["id"], "assistant", answer, sources)
            finished = True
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
            if not finished and parts:
                # the person pressed Stop (the connection closed mid-answer):
                # keep the turn, so the thread reads the same after a reload
                chatstore.add_message(conv["id"], "user", req.question)
                chatstore.add_message(conv["id"], "assistant",
                                      "".join(parts).rstrip()
                                      + "\n\n*Stopped.*", sources)
                log.info("Answer stopped by %s after %d pieces",
                         user["username"], len(parts))
            elif not finished and not history:
                # stopped before a word was written: don't leave an empty
                # conversation in the history
                chatstore.delete_conversation(conv["id"], user["username"])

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


@router.get("/voice")
def voice_status(user: dict = auth.Viewer):
    return {"available": transcribe.available(),
            "model": settings.whisper_model,
            "max_seconds": settings.whisper_max_seconds}


@router.post("/transcribe")
def transcribe_question(audio: UploadFile = File(...),
                        user: dict = auth.Viewer):
    """Spoken question -> text, transcribed locally. The text goes back to
    the composer for the user to check before it is asked."""
    if not transcribe.available():
        raise HTTPException(status_code=503,
                            detail="Voice input is not installed on this server")
    data = audio.file.read(25 * 1_048_576 + 1)
    if len(data) > 25 * 1_048_576:
        raise HTTPException(status_code=413, detail="Recording is too long")
    fd, path = tempfile.mkstemp(suffix=".audio")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        try:
            return transcribe.transcribe(path)
        except Exception as e:
            log.warning("Transcription failed: %s", e)
            raise HTTPException(status_code=422,
                                detail="Could not read that recording") from e
    finally:
        os.unlink(path)
