"""Role-based auth, local and stdlib-only (demo-grade, no external services).

Users live in the same SQLite file as documents; passwords are PBKDF2 hashes;
tokens are HMAC-signed "username|role|expiry" strings. Three roles, strictly
ordered: viewer < officer < admin. Every write action lands in audit_log.

This is deliberately simple: single machine, single org, nothing leaves the
box. It is NOT hardened for the open internet.
"""
import base64
import hashlib
import hmac
import secrets
import time
from pathlib import Path

from fastapi import Depends, HTTPException, Request

from app import store
from app.config import settings

ROLES = {"viewer": 0, "officer": 1, "admin": 2}

# username -> (password, role): seeded on first run so a demo works out of
# the box. Change or remove them through /auth/users (admin).
DEFAULT_USERS = [
    ("admin", "admin@2026", "admin"),
    ("officer", "officer@2026", "officer"),
    ("viewer", "viewer@2026", "viewer"),
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    pw_hash  TEXT NOT NULL,
    salt     TEXT NOT NULL,
    role     TEXT NOT NULL CHECK (role IN ('viewer','officer','admin'))
);
CREATE TABLE IF NOT EXISTS audit_log (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    username TEXT NOT NULL,
    action   TEXT NOT NULL,
    detail   TEXT
);
"""


def _conn():
    c = store._conn()
    c.executescript(_SCHEMA)
    _seed(c)
    return c


def _hash_pw(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def _seed(c) -> None:
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return
    for name, pw, role in DEFAULT_USERS:
        salt = secrets.token_hex(16)
        c.execute("INSERT INTO users VALUES (?,?,?,?)",
                  (name, _hash_pw(pw, salt), salt, role))


def _secret() -> bytes:
    if settings.auth_secret:
        return settings.auth_secret.encode()
    p = Path(settings.chroma_dir).parent / ".auth_secret"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(secrets.token_hex(32))
    return p.read_text().strip().encode()


def make_token(username: str, role: str) -> str:
    exp = int(time.time()) + settings.token_ttl_hours * 3600
    body = f"{username}|{role}|{exp}"
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{body}|{sig}".encode()).decode()


def verify_token(token: str) -> dict | None:
    try:
        body, _, sig = base64.urlsafe_b64decode(token).decode().rpartition("|")
        username, role, exp = body.split("|")
        good = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, good) and int(exp) > time.time():
            return {"username": username, "role": role}
    except Exception:
        pass
    return None


def check_login(username: str, password: str) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE username = ?",
                        (username,)).fetchone()
    if row and hmac.compare_digest(row["pw_hash"],
                                   _hash_pw(password, row["salt"])):
        return {"username": username, "role": row["role"]}
    return None


def audit(username: str, action: str, detail: str = "") -> None:
    from datetime import datetime, timezone
    with _conn() as c:
        c.execute("INSERT INTO audit_log (ts, username, action, detail) "
                  "VALUES (?,?,?,?)",
                  (datetime.now(timezone.utc).isoformat(), username,
                   action, detail))


def audit_entries(limit: int = 200) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT ts, username, action, detail FROM audit_log "
                         "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def require_role(minimum: str):
    """FastAPI dependency: caller must present a token at/above `minimum`."""
    def dep(request: Request) -> dict:
        if not settings.require_auth:
            return {"username": "anonymous", "role": "admin"}
        header = request.headers.get("Authorization", "")
        token = header.removeprefix("Bearer ").strip()
        user = verify_token(token) if token else None
        if user is not None:
            # The token says who; the users table says what they may do
            # now. A demoted or replaced account must not keep its old role
            # for the rest of the token's 12 hours.
            with _conn() as c:
                row = c.execute("SELECT role FROM users WHERE username = ?",
                                (user["username"],)).fetchone()
            user = {**user, "role": row["role"]} if row else None
        if user is None:
            raise HTTPException(status_code=401, detail="login required")
        if ROLES.get(user["role"], -1) < ROLES[minimum]:
            raise HTTPException(
                status_code=403,
                detail=f"needs {minimum} role (you are {user['role']})")
        return user
    return dep


Viewer = Depends(require_role("viewer"))
Officer = Depends(require_role("officer"))
Admin = Depends(require_role("admin"))
