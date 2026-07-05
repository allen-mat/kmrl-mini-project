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
    language    TEXT DEFAULT 'en'            -- 'en' | 'ml' | 'ml+en'
);
"""


def _conn() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    for mig in ("ALTER TABLE documents ADD COLUMN corrected INTEGER DEFAULT 0",
                "ALTER TABLE documents ADD COLUMN entities TEXT",
                "ALTER TABLE documents ADD COLUMN language TEXT DEFAULT 'en'"):
        try:  # migrate databases created before these columns existed
            conn.execute(mig)
        except sqlite3.OperationalError:
            pass
    return conn


def save_document(doc_id: str, filename: str, classification: dict,
                  summary: dict, markdown: str, chunks: int,
                  entities: dict | None = None,
                  language: str = "en") -> None:
    with _conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO documents
               (doc_id, filename, kind, department, doc_type, date, subject,
                confidence, summary, key_points, markdown, cad_meta, chunks,
                processed_at, entities, language)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (doc_id, filename, "document",
             classification.get("department"), classification.get("doc_type"),
             classification.get("date"), classification.get("subject"),
             classification.get("confidence"),
             summary.get("summary"), json.dumps(summary.get("key_points", [])),
             markdown, None, chunks,
             datetime.now(timezone.utc).isoformat(),
             json.dumps(entities) if entities else None, language),
        )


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
    }


def list_documents(department: str | None = None,
                   doc_type: str | None = None,
                   limit: int = 200) -> list[dict]:
    q = "SELECT * FROM documents"
    clauses, params = [], []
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
        total = c.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        by_dept = dict(c.execute(
            "SELECT department, COUNT(*) FROM documents "
            "WHERE department IS NOT NULL GROUP BY department"
        ).fetchall())
        by_type = dict(c.execute(
            "SELECT doc_type, COUNT(*) FROM documents "
            "WHERE doc_type IS NOT NULL GROUP BY doc_type"
        ).fetchall())
        by_month = dict(c.execute(
            "SELECT substr(processed_at, 1, 7), COUNT(*) FROM documents "
            "GROUP BY substr(processed_at, 1, 7) ORDER BY 1"
        ).fetchall())
        avg_conf = c.execute(
            "SELECT AVG(confidence) FROM documents "
            "WHERE confidence IS NOT NULL"
        ).fetchone()[0]
        low_conf = c.execute(
            "SELECT COUNT(*) FROM documents WHERE confidence < 0.7"
        ).fetchone()[0]
        corrected = c.execute(
            "SELECT COUNT(*) FROM documents WHERE corrected = 1"
        ).fetchone()[0]
    return {"total": total, "by_department": by_dept, "by_doc_type": by_type,
            "by_month": by_month,
            "avg_confidence": round(avg_conf, 3) if avg_conf else None,
            "low_confidence": low_conf, "corrected": corrected}
