"""Login, whoami, user administration, and the audit trail."""
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import auth

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(req: LoginRequest):
    user = auth.check_login(req.username, req.password)
    if user is None:
        raise HTTPException(status_code=401, detail="wrong username/password")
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
