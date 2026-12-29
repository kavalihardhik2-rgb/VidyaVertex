"""Teacher and student accounts, classes with join codes, and progress.

Sessions use an httpOnly, SameSite=Lax cookie. Every request that changes data must also send the header
X-Requested-With: vidya, which a page on another site cannot add without the server's permission (CSRF check).
"""
from __future__ import annotations

import os
import re
import time
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, field_validator

from app.accounts import store
from vidya_shared.errors import AppError

router = APIRouter(prefix="/api", tags=["accounts"])

COOKIE = "vidya_session"
USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,30}$")
LANGS = ("en", "hi", "kn", "te")


def _csrf(request: Request) -> None:
    if request.headers.get("x-requested-with") != "vidya":
        raise AppError("csrf_check_failed", "This request is missing the app's security header.", 403)


def current_user(request: Request) -> Optional[dict]:
    return store.user_for_token(request.cookies.get(COOKIE))


def require_user(request: Request) -> dict:
    u = current_user(request)
    if not u:
        raise AppError("not_logged_in", "Please log in first.", 401)
    return u


def require_teacher(u: dict = Depends(require_user)) -> dict:
    if u["role"] != "teacher":
        raise AppError("forbidden", "Only teachers can do this.", 403)
    return u


def require_student(u: dict = Depends(require_user)) -> dict:
    if u["role"] != "student":
        raise AppError("forbidden", "Only students can do this.", 403)
    return u


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE, token, max_age=store.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=os.getenv("COOKIE_SECURE", "0") == "1", path="/")


# ------------------------------------------------------------------ auth
class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=60)
    role: Literal["teacher", "student"]
    grade: Optional[int] = Field(default=None, ge=1, le=12)
    language: str = "en"

    @field_validator("username")
    @classmethod
    def _u(cls, v: str) -> str:
        v = v.strip().lower()
        if not USERNAME_RE.match(v):
            raise ValueError("Use 3 to 30 lowercase letters, numbers, dots or underscores.")
        return v

    @field_validator("language")
    @classmethod
    def _l(cls, v: str) -> str:
        if v not in LANGS:
            raise ValueError("Unsupported language.")
        return v


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class DeleteAccount(BaseModel):
    password: str = Field(min_length=1, max_length=128)


@router.post("/auth/register")
def register(req: RegisterRequest, request: Request, response: Response):
    _csrf(request)
    if req.role == "student" and req.grade is None:
        raise AppError("invalid_input", "Students need to choose their class (1 to 12).", 422)
    salt, digest = store.hash_password(req.password)
    with store.connect() as con:
        if con.execute("SELECT 1 FROM users WHERE username = ?", (req.username,)).fetchone():
            raise AppError("username_taken", "That username is already taken.", 409)
        cur = con.execute("INSERT INTO users(username, name, role, salt, pw_hash, grade, language, created) VALUES(?,?,?,?,?,?,?,?)",
                          (req.username, req.name.strip(), req.role, salt, digest,
                           req.grade if req.role == "student" else None, req.language, time.time()))
        token = store.new_session(con, cur.lastrowid)
        user = dict(con.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())
    _set_cookie(response, token)
    return dict(user=store.public_user(user))


@router.post("/auth/login")
def login(req: LoginRequest, request: Request, response: Response):
    _csrf(request)
    username = req.username.strip().lower()
    ip = request.client.host if request.client else "unknown"
    keys = (f"user:{username}", f"ip:{ip}")
    failed = False
    with store.connect() as con:
        if any(store.is_locked(con, k) for k in keys):
            raise AppError("locked", "Too many failed attempts. Try again in 15 minutes.", 429)
        row = con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not row or not store.verify_password(req.password, row["salt"], row["pw_hash"]):
            for k in keys:
                store.record_failure(con, k)
            failed = True  # raise after the block so the failure count is committed
        else:
            for k in keys:
                store.clear_failures(con, k)
            token = store.new_session(con, row["id"])
    if failed:
        raise AppError("bad_credentials", "Wrong username or password.", 401)
    _set_cookie(response, token)
    return dict(user=store.public_user(dict(row)))


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    _csrf(request)
    store.end_session(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return dict(ok=True)


@router.get("/auth/me")
def me(request: Request):
    return dict(user=store.public_user(current_user(request)))


@router.post("/auth/password")
def change_password(req: PasswordChange, request: Request, u: dict = Depends(require_user)):
    _csrf(request)
    if not store.verify_password(req.current_password, u["salt"], u["pw_hash"]):
        raise AppError("bad_credentials", "Your current password is wrong.", 401)
    salt, digest = store.hash_password(req.new_password)
    with store.connect() as con:
        con.execute("UPDATE users SET salt = ?, pw_hash = ? WHERE id = ?", (salt, digest, u["id"]))
        # Log out other devices: keep only this session.
        token = request.cookies.get(COOKIE)
        con.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (u["id"], store._token_hash(token or "")))
    return dict(ok=True)


@router.post("/auth/delete")
def delete_account(req: DeleteAccount, request: Request, response: Response, u: dict = Depends(require_user)):
    _csrf(request)
    if not store.verify_password(req.password, u["salt"], u["pw_hash"]):
        raise AppError("bad_credentials", "Wrong password.", 401)
    with store.connect() as con:
        con.execute("DELETE FROM users WHERE id = ?", (u["id"],))  # cascades to sessions, classes, memberships, results
    response.delete_cookie(COOKIE, path="/")
    return dict(ok=True)


# ------------------------------------------------------------------ classes
class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class JoinRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)


def _summary(con, student_id: int) -> dict:
    rows = con.execute("SELECT topic, score, total FROM results WHERE user_id = ? ORDER BY created DESC LIMIT 200",
                       (student_id,)).fetchall()
    total = sum(r["total"] for r in rows)
    score = sum(r["score"] for r in rows)
    missed = []
    for r in rows:
        topic = r["topic"].split(" #")[0]  # 3D challenge rounds carry a round id after " #"
        if r["total"] and r["score"] / r["total"] < 0.5 and topic not in missed:
            missed.append(topic)
    return dict(attempts=len(rows), percent=round(100 * score / total) if total else None, needs_help=missed[:5])


@router.post("/classes")
def create_class(req: ClassCreate, request: Request, u: dict = Depends(require_teacher)):
    _csrf(request)
    with store.connect() as con:
        if con.execute("SELECT COUNT(*) FROM classes WHERE teacher_id = ?", (u["id"],)).fetchone()[0] >= 20:
            raise AppError("limit", "A teacher can have up to 20 classes.", 422)
        code = store.new_class_code(con)
        cur = con.execute("INSERT INTO classes(teacher_id, name, code, created) VALUES(?,?,?,?)",
                          (u["id"], req.name.strip(), code, time.time()))
    return dict(id=cur.lastrowid, name=req.name.strip(), code=code)


@router.get("/classes")
def list_classes(u: dict = Depends(require_teacher)):
    out = []
    with store.connect() as con:
        for c in con.execute("SELECT * FROM classes WHERE teacher_id = ? ORDER BY created", (u["id"],)).fetchall():
            students = []
            for s in con.execute("SELECT u.id, u.name, u.username, u.grade FROM memberships m JOIN users u ON u.id = m.student_id "
                                 "WHERE m.class_id = ? ORDER BY u.name", (c["id"],)).fetchall():
                students.append(dict(id=s["id"], name=s["name"], username=s["username"], grade=s["grade"], **_summary(con, s["id"])))
            out.append(dict(id=c["id"], name=c["name"], code=c["code"], students=students))
    return dict(classes=out)


@router.delete("/classes/{class_id}")
def delete_class(class_id: int, request: Request, u: dict = Depends(require_teacher)):
    _csrf(request)
    with store.connect() as con:
        cur = con.execute("DELETE FROM classes WHERE id = ? AND teacher_id = ?", (class_id, u["id"]))
        if cur.rowcount == 0:
            raise AppError("not_found", "Class not found.", 404)
    return dict(ok=True)


@router.post("/classes/join")
def join_class(req: JoinRequest, request: Request, u: dict = Depends(require_student)):
    _csrf(request)
    ip = request.client.host if request.client else "unknown"
    keys = (f"join:{u['id']}", f"joinip:{ip}")
    failed = False
    with store.connect() as con:
        # Class codes are random, but guessing is still limited: 10 wrong codes lock joining for 15 minutes.
        if any(store.is_locked(con, k) for k in keys):
            raise AppError("locked", "Too many wrong class codes. Try again in 15 minutes.", 429)
        c = con.execute("SELECT * FROM classes WHERE code = ?", (req.code.strip().upper(),)).fetchone()
        if not c:
            for k in keys:
                store.record_failure(con, k)
            failed = True  # raise after the block so the failure count is saved
        else:
            for k in keys:
                store.clear_failures(con, k)
            con.execute("INSERT OR REPLACE INTO memberships(student_id, class_id, joined) VALUES(?,?,?)", (u["id"], c["id"], time.time()))
            teacher = con.execute("SELECT name FROM users WHERE id = ?", (c["teacher_id"],)).fetchone()
    if failed:
        raise AppError("not_found", "No class has that code. Check it with your teacher.", 404)
    return dict(class_name=c["name"], teacher=teacher["name"] if teacher else "")


@router.post("/classes/{class_id}/code")
def new_code(class_id: int, request: Request, u: dict = Depends(require_teacher)):
    """Replace a class code. The old code stops working at once; students already in the class stay in it."""
    _csrf(request)
    with store.connect() as con:
        if not con.execute("SELECT 1 FROM classes WHERE id = ? AND teacher_id = ?", (class_id, u["id"])).fetchone():
            raise AppError("not_found", "Class not found.", 404)
        code = store.new_class_code(con)
        con.execute("UPDATE classes SET code = ? WHERE id = ?", (code, class_id))
    return dict(id=class_id, code=code)


@router.post("/classes/leave")
def leave_class(request: Request, u: dict = Depends(require_student)):
    _csrf(request)
    with store.connect() as con:
        con.execute("DELETE FROM memberships WHERE student_id = ?", (u["id"],))
    return dict(ok=True)


@router.get("/me/class")
def my_class(u: dict = Depends(require_student)):
    with store.connect() as con:
        row = con.execute("SELECT c.name, u.name AS teacher FROM memberships m JOIN classes c ON c.id = m.class_id "
                          "JOIN users u ON u.id = c.teacher_id WHERE m.student_id = ?", (u["id"],)).fetchone()
    return dict(class_info=dict(name=row["name"], teacher=row["teacher"]) if row else None)


# ------------------------------------------------------------------ progress
class ResultIn(BaseModel):
    kind: Literal["quiz", "stem_practice", "village_check", "explore3d_quiz"]
    topic: str = Field(min_length=1, max_length=120)
    score: int = Field(ge=0, le=100)
    total: int = Field(ge=1, le=100)


@router.post("/progress")
def add_result(req: ResultIn, request: Request, u: dict = Depends(require_user)):
    _csrf(request)
    if req.score > req.total:
        raise AppError("invalid_input", "Score can't be more than the total.", 422)
    with store.connect() as con:
        con.execute("INSERT INTO results(user_id, kind, topic, score, total, created) VALUES(?,?,?,?,?,?)",
                    (u["id"], req.kind, req.topic.strip(), req.score, req.total, time.time()))
    return dict(ok=True)


@router.get("/progress")
def my_progress(u: dict = Depends(require_user)):
    with store.connect() as con:
        rows = con.execute("SELECT kind, topic, score, total, created FROM results WHERE user_id = ? ORDER BY created DESC LIMIT 50",
                           (u["id"],)).fetchall()
        summary = _summary(con, u["id"])
    return dict(results=[dict(r) for r in rows], summary=summary)
