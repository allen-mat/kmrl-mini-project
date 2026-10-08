"""Conversation history for Ask-the-archive (same SQLite file as documents).

Each user gets their own conversation list; messages keep the sources the
answer cited so old threads stay auditable.
"""
import json
import secrets
from datetime import datetime, timezone

from app import store

_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id         TEXT PRIMARY KEY,
    username   TEXT NOT NULL,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    conv_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role    TEXT NOT NULL CHECK (role IN ('user','assistant')),
    content TEXT NOT NULL,
    sources TEXT,          -- JSON list (assistant messages)
    ts      TEXT NOT NULL
);
"""


def _conn():
    c = store._conn()
    c.executescript(_SCHEMA)
    return c


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_conversation(username: str, title: str) -> dict:
    conv = {"id": secrets.token_hex(8), "username": username,
            "title": title[:80], "created_at": _now(), "updated_at": _now()}
    with _conn() as c:
        c.execute("INSERT INTO conversations VALUES (?,?,?,?,?)",
                  tuple(conv.values()))
    return conv


def list_conversations(username: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT c.*, COUNT(m.id) AS messages FROM conversations c "
            "LEFT JOIN messages m ON m.conv_id = c.id "
            "WHERE c.username = ? GROUP BY c.id "
            "ORDER BY c.updated_at DESC LIMIT 50", (username,)).fetchall()
    return [dict(r) for r in rows]


def get_conversation(conv_id: str, username: str) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM conversations WHERE id = ? "
                        "AND username = ?", (conv_id, username)).fetchone()
    return dict(row) if row else None


def get_messages(conv_id: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT role, content, sources, ts FROM messages "
                         "WHERE conv_id = ? ORDER BY id", (conv_id,)).fetchall()
    out = []
    for r in rows:
        m = dict(r)
        m["sources"] = json.loads(m["sources"]) if m["sources"] else None
        out.append(m)
    return out


def add_message(conv_id: str, role: str, content: str,
                sources: list | None = None) -> None:
    with _conn() as c:
        c.execute("INSERT INTO messages (conv_id, role, content, sources, ts) "
                  "VALUES (?,?,?,?,?)",
                  (conv_id, role, content,
                   json.dumps(sources) if sources else None, _now()))
        c.execute("UPDATE conversations SET updated_at = ? WHERE id = ?",
                  (_now(), conv_id))


def delete_conversation(conv_id: str, username: str) -> bool:
    with _conn() as c:
        cur = c.execute("DELETE FROM conversations WHERE id = ? "
                        "AND username = ?", (conv_id, username))
        if cur.rowcount == 0:       # not this user's: leave its messages be
            return False
        c.execute("DELETE FROM messages WHERE conv_id = ?", (conv_id,))
    return True
