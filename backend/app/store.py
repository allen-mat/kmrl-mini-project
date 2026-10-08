"""Lightweight document store (SQLite, stdlib only).

ChromaDB holds chunk vectors for search; this store holds the per-document
record — classification, summary, markdown — so the UI can list documents and
show a full document view. One row per processed file, keyed by doc_id.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings

_DB_PATH = Path(settings.chroma_dir).parent / "documents.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id      TEXT PRIMARY KEY,
    filename    TEXT NOT NULL,
    kind        TEXT NOT NULL,              -- 'document' | 'cad'
    department  TEXT,
    doc_type    TEXT,
    date        TEXT,
    subject     TEXT,
    confidence  REAL,
    summary     TEXT,
    key_points  TEXT,                       -- JSON list
    markdown    TEXT,                       -- converted content (documents)
    cad_meta    TEXT,                       -- JSON dict (cad assets)
    chunks      INTEGER DEFAULT 0,
    processed_at TEXT NOT NULL,
    corrected   INTEGER DEFAULT 0,           -- 1 = labels fixed by a human
    entities    TEXT,                        -- JSON: refs/dates/deadlines/...
    language    TEXT DEFAULT 'en',           -- 'en' | 'ml' | 'ml+en'
    status      TEXT DEFAULT 'ready',        -- 'processing'|'ready'|'error'
    error       TEXT,                        -- failure detail when 'error'
    hidden      INTEGER DEFAULT 0,           -- 1 = suppressed duplicate copy
    duplicate_of TEXT                        -- canonical doc_id if hidden
);
"""

_DUPLICATE_REVIEW_SCHEMA = """
CREATE TABLE IF NOT EXISTS duplicate_reviews (
    pair_key      TEXT PRIMARY KEY,
    doc_a         TEXT NOT NULL,
    doc_b         TEXT NOT NULL,
    decision      TEXT NOT NULL CHECK (
        decision IN ('keep_both', 'hide_duplicate')
    ),
    kept_doc_id   TEXT,
    hidden_doc_id TEXT,
    reviewed_at   TEXT NOT NULL
);
"""

_VISIBLE_CLAUSE = ("(status IS NULL OR status = 'ready') "
                   "AND COALESCE(hidden, 0) = 0")


_READY: set[str] = set()


def _conn() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    if str(_DB_PATH) in _READY:
        return conn
    # Once per database file: WAL lets the UI read while a background
    # upload writes, instead of hitting "database is locked".
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(_SCHEMA)
    conn.execute(_DUPLICATE_REVIEW_SCHEMA)
    for mig in ("ALTER TABLE documents ADD COLUMN corrected INTEGER DEFAULT 0",
                "ALTER TABLE documents ADD COLUMN entities TEXT",
                "ALTER TABLE documents ADD COLUMN language TEXT DEFAULT 'en'",
                "ALTER TABLE documents ADD COLUMN status TEXT DEFAULT 'ready'",
                "ALTER TABLE documents ADD COLUMN error TEXT",
                "ALTER TABLE documents ADD COLUMN hidden INTEGER DEFAULT 0",
                "ALTER TABLE documents ADD COLUMN duplicate_of TEXT"):
        try:  # migrate databases created before these columns existed
            conn.execute(mig)
        except sqlite3.OperationalError:
            pass
    _READY.add(str(_DB_PATH))
    return conn


def save_document(doc_id: str, filename: str, classification: dict,
                  summary: dict, markdown: str, chunks: int,
                  entities: dict | None = None,
                  language: str = "en") -> None:
    """Write a processed document. On a re-read of an existing record the
    human's decisions survive: labels a person corrected stay, and so does
    a removal or duplicate hiding (INSERT OR REPLACE used to reset all
    three to defaults)."""
    with _conn() as c:
        c.execute(
            """INSERT INTO documents
               (doc_id, filename, kind, department, doc_type, date, subject,
                confidence, summary, key_points, markdown, cad_meta, chunks,
                processed_at, entities, language)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(doc_id) DO UPDATE SET
                 filename = excluded.filename, kind = excluded.kind,
                 department = CASE WHEN corrected = 1 THEN department
                                   ELSE excluded.department END,
                 doc_type = CASE WHEN corrected = 1 THEN doc_type
                                 ELSE excluded.doc_type END,
                 date = excluded.date, subject = excluded.subject,
                 confidence = excluded.confidence, summary = excluded.summary,
                 key_points = excluded.key_points,
                 markdown = excluded.markdown, cad_meta = excluded.cad_meta,
                 chunks = excluded.chunks,
                 processed_at = excluded.processed_at,
                 entities = excluded.entities, language = excluded.language,
                 status = 'ready', error = NULL""",
            (doc_id, filename, "document",
             classification.get("department"), classification.get("doc_type"),
             classification.get("date"), classification.get("subject"),
             classification.get("confidence"),
             summary.get("summary"), json.dumps(summary.get("key_points", [])),
             markdown, None, chunks,
             datetime.now(timezone.utc).isoformat(),
             json.dumps(entities) if entities else None, language),
        )


def set_classification(doc_id: str, classification: dict) -> None:
    """Model labels for a record that was saved before it was classified.
    Labels a person corrected are kept."""
    with _conn() as c:
        c.execute("UPDATE documents SET "
                  "department = CASE WHEN corrected = 1 THEN department "
                  "ELSE ? END, "
                  "doc_type = CASE WHEN corrected = 1 THEN doc_type "
                  "ELSE ? END, "
                  "date = ?, subject = ?, confidence = ? WHERE doc_id = ?",
                  (classification.get("department"),
                   classification.get("doc_type"),
                   classification.get("date"), classification.get("subject"),
                   classification.get("confidence"), doc_id))


def set_date(doc_id: str, date: str | None) -> None:
    with _conn() as c:
        c.execute("UPDATE documents SET date = ? WHERE doc_id = ?",
                  (date, doc_id))


def update_enrichment(doc_id: str, summary: dict,
                      entities: dict | None) -> None:
    """Fill in the summary/key points/entities of an already-ready record
    (the pipeline's second phase)."""
    with _conn() as c:
        c.execute("UPDATE documents SET summary = ?, key_points = ?, "
                  "entities = ? WHERE doc_id = ?",
                  (summary.get("summary"),
                   json.dumps(summary.get("key_points", [])),
                   json.dumps(entities) if entities else None, doc_id))


def save_pending(doc_id: str, filename: str) -> None:
    """Placeholder row while the pipeline runs in the background, so the UI
    can show the upload immediately and poll it until it's ready."""
    with _conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO documents
               (doc_id, filename, kind, processed_at, status)
               VALUES (?,?,?,?,?)""",
            (doc_id, filename, "document",
             datetime.now(timezone.utc).isoformat(), "processing"),
        )


def fail_interrupted() -> int:
    """Rows still 'processing' at startup were cut off by a restart: their
    background task is gone, so they would spin in the UI forever."""
    with _conn() as c:
        cur = c.execute("UPDATE documents SET status = 'error', error = ? "
                        "WHERE status = 'processing'",
                        ("interrupted by a server restart — upload again",))
        return cur.rowcount


def mark_error(doc_id: str, message: str) -> None:
    with _conn() as c:
        c.execute("UPDATE documents SET status = 'error', error = ? "
                  "WHERE doc_id = ?", (message[:500], doc_id))


def save_cad(doc_id: str, filename: str, cad_meta: dict, chunks: int) -> None:
    with _conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO documents
               (doc_id, filename, kind, department, doc_type, date, subject,
                confidence, summary, key_points, markdown, cad_meta, chunks,
                processed_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (doc_id, filename, "cad", "Engineering", "Drawing", None,
             filename, None, None, None, None,
             json.dumps({k: v for k, v in cad_meta.items()
                         if k != "indexable_text"}),
             chunks, datetime.now(timezone.utc).isoformat()),
        )


def _row_to_summary(row: sqlite3.Row) -> dict:
    return {
        "doc_id": row["doc_id"],
        "filename": row["filename"],
        "kind": row["kind"],
        "department": row["department"],
        "doc_type": row["doc_type"],
        "date": row["date"],
        "subject": row["subject"],
        "confidence": row["confidence"],
        "summary": row["summary"],
        "chunks": row["chunks"],
        "processed_at": row["processed_at"],
        "corrected": bool(row["corrected"]),
        "language": row["language"] or "en",
        "status": row["status"] or "ready",
        "error": row["error"],
        "hidden": bool(row["hidden"]),
        "duplicate_of": row["duplicate_of"],
    }


def list_documents(department: str | None = None,
                   doc_type: str | None = None,
                   limit: int = 200) -> list[dict]:
    q = "SELECT * FROM documents"
    # only fully processed rows — in-flight/failed uploads are visible via
    # GET /documents/{doc_id}, not in archive listings
    clauses, params = [_VISIBLE_CLAUSE], []
    if department:
        clauses.append("department = ?")
        params.append(department)
    if doc_type:
        clauses.append("doc_type = ?")
        params.append(doc_type)
    if clauses:
        q += " WHERE " + " AND ".join(clauses)
    q += " ORDER BY processed_at DESC LIMIT ?"
    params.append(limit)
    with _conn() as c:
        return [_row_to_summary(r) for r in c.execute(q, params)]


def get_document(doc_id: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
        ).fetchone()
    if row is None:
        return None
    full = _row_to_summary(row)
    full["key_points"] = json.loads(row["key_points"] or "[]")
    full["markdown"] = row["markdown"]
    full["cad_meta"] = json.loads(row["cad_meta"] or "null")
    full["entities"] = json.loads(row["entities"] or "null")
    return full


def get_document_summary(doc_id: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
        ).fetchone()
    return _row_to_summary(row) if row else None


def update_labels(doc_id: str, department: str | None = None,
                  doc_type: str | None = None) -> dict | None:
    """Human correction of the model's classification. Marks the row
    corrected so it can be exported as future fine-tuning data."""
    sets, params = ["corrected = 1"], []
    if department:
        sets.append("department = ?")
        params.append(department)
    if doc_type:
        sets.append("doc_type = ?")
        params.append(doc_type)
    params.append(doc_id)
    with _conn() as c:
        cur = c.execute(
            f"UPDATE documents SET {', '.join(sets)} WHERE doc_id = ?", params)
        if cur.rowcount == 0:
            return None
    return get_document(doc_id)


def list_corrections() -> list[dict]:
    """Human-corrected documents with their text, for training-data export."""
    with _conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, department, doc_type, markdown "
            "FROM documents WHERE corrected = 1 AND markdown IS NOT NULL"
        ).fetchall()
    return [dict(r) for r in rows]


def stats() -> dict:
    with _conn() as c:
        total = c.execute(
            f"SELECT COUNT(*) FROM documents WHERE {_VISIBLE_CLAUSE}"
        ).fetchone()[0]
        by_dept = dict(c.execute(
            "SELECT department, COUNT(*) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} AND department IS NOT NULL "
            "GROUP BY department"
        ).fetchall())
        by_type = dict(c.execute(
            "SELECT doc_type, COUNT(*) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} AND doc_type IS NOT NULL "
            "GROUP BY doc_type"
        ).fetchall())
        by_month = dict(c.execute(
            "SELECT substr(processed_at, 1, 7), COUNT(*) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} "
            "GROUP BY substr(processed_at, 1, 7) ORDER BY 1"
        ).fetchall())
        avg_conf = c.execute(
            "SELECT AVG(confidence) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} AND confidence IS NOT NULL"
        ).fetchone()[0]
        low_conf = c.execute(
            f"SELECT COUNT(*) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} AND confidence < 0.7"
        ).fetchone()[0]
        corrected = c.execute(
            f"SELECT COUNT(*) FROM documents "
            f"WHERE {_VISIBLE_CLAUSE} AND corrected = 1"
        ).fetchone()[0]
    return {"total": total, "by_department": by_dept, "by_doc_type": by_type,
            "by_month": by_month,
            "avg_confidence": round(avg_conf, 3) if avg_conf else None,
            "low_confidence": low_conf, "corrected": corrected}


def visible_doc_ids() -> set[str]:
    with _conn() as c:
        rows = c.execute(
            f"SELECT doc_id FROM documents WHERE {_VISIBLE_CLAUSE}"
        ).fetchall()
    return {r["doc_id"] for r in rows}


def duplicate_pair_key(doc_a: str, doc_b: str) -> str:
    a, b = sorted((doc_a, doc_b))
    return f"{a}::{b}"


def duplicate_review_keys() -> set[str]:
    with _conn() as c:
        rows = c.execute("SELECT pair_key FROM duplicate_reviews").fetchall()
    return {r["pair_key"] for r in rows}


def resolve_duplicate(keep_doc_id: str, hide_doc_id: str) -> dict | None:
    """Hide one copy from the archive while retaining it for auditability."""
    keep = get_document_summary(keep_doc_id)
    hide = get_document_summary(hide_doc_id)
    if keep is None or hide is None:
        return None
    now = datetime.now(timezone.utc).isoformat()
    doc_a, doc_b = sorted((keep_doc_id, hide_doc_id))
    with _conn() as c:
        c.execute("UPDATE documents SET hidden = 1, duplicate_of = ? "
                  "WHERE doc_id = ?", (keep_doc_id, hide_doc_id))
        c.execute(
            """INSERT OR REPLACE INTO duplicate_reviews
               (pair_key, doc_a, doc_b, decision, kept_doc_id, hidden_doc_id,
                reviewed_at)
               VALUES (?,?,?,?,?,?,?)""",
            (duplicate_pair_key(keep_doc_id, hide_doc_id), doc_a, doc_b,
             "hide_duplicate", keep_doc_id, hide_doc_id, now),
        )
    return {
        "decision": "hide_duplicate",
        "keep": get_document_summary(keep_doc_id),
        "hidden": get_document_summary(hide_doc_id),
        "reviewed_at": now,
    }


def set_removed(doc_id: str, removed: bool) -> dict | None:
    """Take a document out of the archive (or put it back). Soft: the record,
    its passages and the audit trail stay; it just stops appearing in
    listings, search and answers."""
    if get_document_summary(doc_id) is None:
        return None
    with _conn() as c:
        c.execute("UPDATE documents SET hidden = ?, duplicate_of = NULL "
                  "WHERE doc_id = ?", (1 if removed else 0, doc_id))
    return get_document_summary(doc_id)


def list_removed(limit: int = 200) -> list[dict]:
    """Documents a person removed (not duplicates hidden in review)."""
    with _conn() as c:
        rows = c.execute("SELECT * FROM documents WHERE COALESCE(hidden, 0) = 1"
                         " AND duplicate_of IS NULL ORDER BY processed_at DESC"
                         " LIMIT ?", (limit,)).fetchall()
    return [_row_to_summary(r) for r in rows]


def keep_both_duplicate(doc_a: str, doc_b: str) -> dict | None:
    first = get_document_summary(doc_a)
    second = get_document_summary(doc_b)
    if first is None or second is None:
        return None
    now = datetime.now(timezone.utc).isoformat()
    a, b = sorted((doc_a, doc_b))
    with _conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO duplicate_reviews
               (pair_key, doc_a, doc_b, decision, kept_doc_id, hidden_doc_id,
                reviewed_at)
               VALUES (?,?,?,?,?,?,?)""",
            (duplicate_pair_key(doc_a, doc_b), a, b, "keep_both",
             None, None, now),
        )
    return {
        "decision": "keep_both",
        "documents": [first, second],
        "reviewed_at": now,
    }


def reopen_duplicate(doc_a: str, doc_b: str) -> dict | None:
    key = duplicate_pair_key(doc_a, doc_b)
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM duplicate_reviews WHERE pair_key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        if row["hidden_doc_id"]:
            c.execute("UPDATE documents SET hidden = 0, duplicate_of = NULL "
                      "WHERE doc_id = ?", (row["hidden_doc_id"],))
        c.execute("DELETE FROM duplicate_reviews WHERE pair_key = ?", (key,))
    return dict(row)


def list_duplicate_resolutions(limit: int = 200) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM duplicate_reviews ORDER BY reviewed_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for row in rows:
        doc_a = get_document_summary(row["doc_a"])
        doc_b = get_document_summary(row["doc_b"])
        out.append({
            "pair_key": row["pair_key"],
            "decision": row["decision"],
            "reviewed_at": row["reviewed_at"],
            "kept_doc_id": row["kept_doc_id"],
            "hidden_doc_id": row["hidden_doc_id"],
            "documents": [doc_a, doc_b],
        })
    return out
