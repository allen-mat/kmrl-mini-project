"""Login, whoami, user administration, and the audit trail."""
import secrets
import threading
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app import auth

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


# Failed-login throttle: after 5 wrong passwords for one username within
# _WINDOW_S, that username is refused for _LOCK_S. Per address the limit is
# 20 — high, because on this single-machine app every user signs in from
# the same address, and one person's typos must not lock everyone out; it
# only stops one address guessing across many usernames. In memory: a
# restart clears it, which is fine here.
_WINDOW_S, _LOCK_S = 600, 60
_LIMITS = {"user": 5, "ip": 20}
_fails: dict[str, list[float]] = {}
_fails_lock = threading.Lock()


def _locked_for(keys: list[str]) -> int:
    now = time.time()
    with _fails_lock:
        worst = 0
        for k in keys:
            recent = [t for t in _fails.get(k, []) if now - t < _WINDOW_S]
            _fails[k] = recent
            if len(recent) >= _LIMITS[k.split(":", 1)[0]]:
                worst = max(worst, int(_LOCK_S - (now - recent[-1])) + 1)
        return max(worst, 0)


def _record_failure(keys: list[str]) -> None:
    with _fails_lock:
        for k in keys:
            _fails.setdefault(k, []).append(time.time())


@router.post("/login")
def login(req: LoginRequest, request: Request):
    keys = [f"user:{req.username.strip().lower()}",
            f"ip:{request.client.host if request.client else '?'}"]
    wait = _locked_for(keys)
    if wait > 0:
        raise HTTPException(
            status_code=429, headers={"Retry-After": str(wait)},
            detail=f"Too many wrong passwords. Try again in {wait} seconds.")
    user = auth.check_login(req.username, req.password)
    if user is None:
        _record_failure(keys)
        auth.audit(req.username[:40], "login_failed")
        raise HTTPException(status_code=401, detail="wrong username/password")
    with _fails_lock:
        for k in keys:
            _fails.pop(k, None)
    auth.audit(user["username"], "login")
    return {"token": auth.make_token(**user), **user}


@router.get("/me")
def me(user: dict = auth.Viewer):
    return user


class NewUser(BaseModel):
    username: str = Field(..., min_length=2, max_length=40,
                          pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=6)
    role: str


@router.get("/users")
def list_users(user: dict = auth.Admin):
    with auth._conn() as c:
        rows = c.execute("SELECT username, role FROM users").fetchall()
    return {"users": [dict(r) for r in rows]}


@router.post("/users")
def create_user(req: NewUser, user: dict = auth.Admin):
    if req.role not in auth.ROLES:
        raise HTTPException(status_code=422,
                            detail=f"role must be one of {list(auth.ROLES)}")
    salt = secrets.token_hex(16)
    with auth._conn() as c:
        c.execute("INSERT OR REPLACE INTO users VALUES (?,?,?,?)",
                  (req.username, auth._hash_pw(req.password, salt), salt,
                   req.role))
    auth.audit(user["username"], "user_upsert",
               f"{req.username} -> {req.role}")
    return {"username": req.username, "role": req.role}


@router.get("/audit")
def audit_trail(limit: int = 200, user: dict = auth.Admin):
    """Who did what, newest first — governance for a public-sector archive."""
    return {"entries": auth.audit_entries(min(limit, 1000))}
