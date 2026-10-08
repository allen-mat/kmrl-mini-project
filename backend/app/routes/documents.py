"""List and inspect processed documents (backed by the SQLite store)."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app import auth, store
from app.config import settings

router = APIRouter(prefix="/documents", tags=["documents"])


class LabelPatch(BaseModel):
    department: str | None = None
    doc_type: str | None = None


class DuplicateHideRequest(BaseModel):
    keep_doc_id: str
    hide_doc_id: str


class DuplicatePairRequest(BaseModel):
    doc_a: str
    doc_b: str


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

    visible = store.visible_doc_ids()
    reviewed = store.duplicate_review_keys()
    pairs = []
    for pair in embed.find_duplicates(threshold):
        a, b = [d.get("doc_id") for d in pair["documents"]]
        if not a or not b:
            continue
        if a not in visible or b not in visible:
            continue
        if store.duplicate_pair_key(a, b) in reviewed:
            continue
        docs = [store.get_document_summary(a), store.get_document_summary(b)]
        if not docs[0] or not docs[1]:
            continue
        pairs.append({"score": pair["score"], "documents": docs})
    return {"threshold": threshold, "pairs": pairs}


@router.get("/duplicates/resolutions")
def duplicate_resolutions(limit: int = Query(100, ge=1, le=500)):
    """Resolved duplicate decisions: hidden copies and 'keep both' calls."""
    return {"resolved": store.list_duplicate_resolutions(limit)}


@router.post("/duplicates/hide")
def hide_duplicate(req: DuplicateHideRequest, user: dict = auth.Officer):
    """Suppress one duplicate copy from normal archive/search views."""
    if req.keep_doc_id == req.hide_doc_id:
        raise HTTPException(status_code=422,
                            detail="keep_doc_id and hide_doc_id must differ")
    res = store.resolve_duplicate(req.keep_doc_id, req.hide_doc_id)
    if res is None:
        raise HTTPException(status_code=404, detail="document not found")
    auth.audit(user["username"], "duplicate_hidden",
               f"{req.hide_doc_id} -> duplicate of {req.keep_doc_id}")
    return res


@router.post("/duplicates/keep-both")
def keep_both_duplicates(req: DuplicatePairRequest, user: dict = auth.Officer):
    """Mark a near-duplicate pair as intentionally kept (false positive or
    meaningful revision pair) so it stops reappearing in the queue."""
    if req.doc_a == req.doc_b:
        raise HTTPException(status_code=422, detail="documents must differ")
    res = store.keep_both_duplicate(req.doc_a, req.doc_b)
    if res is None:
        raise HTTPException(status_code=404, detail="document not found")
    auth.audit(user["username"], "duplicate_kept_both",
               f"{req.doc_a} + {req.doc_b}")
    return res


@router.post("/duplicates/reopen")
def reopen_duplicate(req: DuplicatePairRequest, user: dict = auth.Officer):
    """Undo a prior duplicate decision, restoring any hidden copy."""
    res = store.reopen_duplicate(req.doc_a, req.doc_b)
    if res is None:
        raise HTTPException(status_code=404,
                            detail="duplicate decision not found")
    auth.audit(user["username"], "duplicate_reopened",
               f"{req.doc_a} + {req.doc_b}")
    return {"reopened": res["pair_key"], "decision": res["decision"]}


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
    """Deadlines and action items extracted across the archive — the 'what
    needs attention' feed. Upcoming ones first, soonest first; then undated;
    then those already past, most recent first, flagged `passed`."""
    import json as _json
    from datetime import date as _date

    today = _date.today().isoformat()

    items = []
    with store._conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, department, entities FROM documents "
            "WHERE entities IS NOT NULL AND "
            "(status IS NULL OR status = 'ready') AND COALESCE(hidden, 0) = 0"
        ).fetchall()
    for r in rows:
        ent = _json.loads(r["entities"] or "{}")
        for d in ent.get("deadlines", []):
            items.append({"doc_id": r["doc_id"], "filename": r["filename"],
                          "department": r["department"],
                          "date": d.get("date"), "what": d.get("what"),
                          "passed": bool(d.get("date"))
                          and d.get("date") < today})
    upcoming = sorted((i for i in items if i["date"] and not i["passed"]),
                      key=lambda i: i["date"])
    undated = [i for i in items if not i["date"]]
    passed = sorted((i for i in items if i["passed"]),
                    key=lambda i: i["date"], reverse=True)
    return {"actions": upcoming + undated + passed,
            "upcoming": len(upcoming), "passed": len(passed)}


@router.get("/actions.ics")
def actions_calendar():
    """Extracted deadlines as an iCalendar file — import into Outlook or
    Google Calendar so compliance dates live where staff already look."""
    import json as _json

    from fastapi.responses import Response

    events = []
    with store._conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, entities FROM documents "
            "WHERE entities IS NOT NULL AND "
            "(status IS NULL OR status = 'ready') AND COALESCE(hidden, 0) = 0"
        ).fetchall()
    for r in rows:
        for d in _json.loads(r["entities"] or "{}").get("deadlines", []):
            date = (d.get("date") or "").replace("-", "")
            if len(date) != 8 or not date.isdigit():
                continue
            what = (d.get("what") or "").replace("\n", " ")
            events.append(
                "BEGIN:VEVENT\r\n"
                f"UID:{r['doc_id']}-{date}@kmrl-docs\r\n"
                f"DTSTART;VALUE=DATE:{date}\r\n"
                f"SUMMARY:{what}\r\n"
                f"DESCRIPTION:From {r['filename']} (KMRL document archive)\r\n"
                "END:VEVENT")
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"
           "PRODID:-//KMRL Document Intelligence//EN\r\n"
           + "\r\n".join(events) + "\r\nEND:VCALENDAR\r\n")
    return Response(content=ics, media_type="text/calendar",
                    headers={"Content-Disposition":
                             'attachment; filename="kmrl_deadlines.ics"'})


@router.get("/digest.md")
def weekly_digest(days: int = Query(7, ge=1, le=90)):
    """Markdown digest of recent activity per department — new documents and
    upcoming deadlines. Print it, mail it, or paste it into the weekly note."""
    import json as _json
    from datetime import datetime, timedelta, timezone

    from fastapi.responses import Response

    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    docs = [d for d in store.list_documents(limit=1000)
            if d["processed_at"] >= cutoff]
    by_dept: dict = {}
    for d in docs:
        by_dept.setdefault(d["department"] or "Uncatalogued", []).append(d)

    today = datetime.now(timezone.utc).date().isoformat()
    lines = [f"# KMRL archive digest — last {days} days", ""]
    lines += [f"*Generated {today} · {len(docs)} new document(s)*", ""]
    for dept in sorted(by_dept):
        lines.append(f"## {dept}")
        for d in by_dept[dept]:
            lines.append(f"- **{d['filename']}** ({d['doc_type']}) — "
                         f"{d['summary'] or d['subject'] or ''}")
        lines.append("")
    upcoming = []
    with store._conn() as c:
        for r in c.execute("SELECT filename, entities FROM documents "
                           "WHERE entities IS NOT NULL").fetchall():
            for dl in _json.loads(r["entities"] or "{}").get("deadlines", []):
                if dl.get("date") and dl["date"] >= today:
                    upcoming.append((dl["date"], dl["what"], r["filename"]))
    if upcoming:
        lines.append("## Upcoming deadlines")
        for date, what, fn in sorted(upcoming):
            lines.append(f"- **{date}** — {what} *({fn})*")
    return Response(content="\n".join(lines) + "\n",
                    media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition":
                             'attachment; filename="kmrl_digest.md"'})


@router.get("/{doc_id}/references")
def cross_references(doc_id: str):
    """Documents linked by extracted reference numbers: which docs this one
    cites, and which docs cite it. The archive becomes a web, not a pile."""
    import json as _json

    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    my_refs = set((doc.get("entities") or {}).get("reference_numbers", []))

    cites, cited_by = [], []
    with store._conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, department, doc_type, entities, markdown "
            "FROM documents WHERE doc_id != ? AND "
            "(status IS NULL OR status = 'ready') AND COALESCE(hidden, 0) = 0",
            (doc_id,),
        ).fetchall()
    for r in rows:
        other_refs = set(_json.loads(r["entities"] or "{}")
                         .get("reference_numbers", []))
        summary = {"doc_id": r["doc_id"], "filename": r["filename"],
                   "department": r["department"], "doc_type": r["doc_type"]}
        # our ref appears in their refs or text -> they cite us
        if any(ref and (ref in other_refs or ref in (r["markdown"] or ""))
               for ref in my_refs):
            cited_by.append({**summary,
                             "via": sorted(my_refs & other_refs) or
                                    sorted(my_refs)[:1]})
        # their ref appears in our text -> we cite them
        elif any(ref and ref in (doc.get("markdown") or "")
                 for ref in other_refs):
            cites.append({**summary, "via": sorted(other_refs)[:1]})
    return {"doc_id": doc_id, "references": my_refs and sorted(my_refs) or [],
            "cites": cites, "cited_by": cited_by}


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


_PRECEDENT_MIN = 0.85


@router.post("/{doc_id}/noting")
def draft_noting(doc_id: str, user: dict = auth.Officer):
    """Draft an office noting sheet for this document — subject, gist,
    precedents from similar documents, recommended action. A starting
    point for the officer, generated entirely on this machine."""
    from app.pipeline import process

    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    if doc.get("kind") == "cad" or not doc.get("markdown"):
        raise HTTPException(status_code=400,
                            detail="noting drafts need a text document")
    with process.interactive():          # background summaries step aside
        return _draft_noting(doc_id, doc, user)


def _draft_noting(doc_id: str, doc: dict, user: dict) -> dict:
    from app.pipeline import embed
    from app.pipeline.llm import chat, strip_fences

    # Every KMRL document is ~0.77 similar to every other (same letterhead,
    # same vocabulary), and given those the model wrote "likely contains…"
    # guesses. Only genuinely close documents count as precedents.
    precedents = [p for p in embed.similar_to(doc_id, k=3)
                  if p.get("score", 0) >= _PRECEDENT_MIN]
    prec_text = "\n".join(
        f"- {p.get('filename')} ({p.get('department')}/{p.get('doc_type')}): "
        f"{(p.get('summary') or '')[:150]}" for p in precedents) or "none"

    draft = chat(
        f"Document:\n{doc['markdown'][:5000]}\n\n"
        f"Related earlier documents (precedents):\n{prec_text}\n\n"
        "Draft the noting sheet.",
        system=(
            "You draft file notings for KMRL officers (Indian public-sector "
            "office format). Produce, in Markdown: **Subject**, **Reference** "
            "(document refs if present), **Gist** (2-3 sentences), "
            "**Precedents** (from the related documents, if relevant), "
            "**Points for consideration** (bullets), and **Recommendation** "
            "(one clear sentence, may propose 'for approval' / 'for "
            "information' / 'needs clarification'). Formal, factual, "
            "nothing invented. List a related document under Precedents "
            "only if its summary shows it bears on this subject, saying "
            "how; otherwise write 'None on file'. Do not guess what a "
            "document might contain."),
        temperature=0.2)
    draft = strip_fences(draft)
    auth.audit(user["username"], "noting_draft", doc["filename"])
    return {"doc_id": doc_id, "noting": draft,
            "precedents": [p.get("doc_id") for p in precedents]}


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
    visible = store.visible_doc_ids()
    similar = [s for s in embed.similar_to(doc_id, k=k + 6)
               if s["doc_id"] in visible][:k]
    return {"doc_id": doc_id, "similar": similar}
