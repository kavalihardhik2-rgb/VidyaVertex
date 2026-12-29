"""SQLite storage for teacher and student accounts, classes and progress.

Fine for one school server or a demo. A multi-school deployment should move to PostgreSQL.
Passwords are hashed with PBKDF2-SHA256 (600,000 iterations, random salt). Session tokens are random and
only their SHA-256 hash is stored, so a copied database file does not reveal live sessions.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import string
import time
from contextlib import contextmanager
from pathlib import Path

ITERATIONS = 600_000
SESSION_DAYS = 14
LOCK_AFTER = 10          # failed logins
LOCK_SECONDS = 15 * 60   # lock-out window

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('teacher','student')), salt TEXT NOT NULL, pw_hash TEXT NOT NULL,
  grade INTEGER, language TEXT NOT NULL DEFAULT 'en', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS classes(
  id INTEGER PRIMARY KEY, teacher_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS memberships(
  student_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE, joined REAL NOT NULL);
CREATE TABLE IF NOT EXISTS results(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, topic TEXT NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS login_failures(key TEXT PRIMARY KEY, count INTEGER NOT NULL, first REAL NOT NULL, locked_until REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_results_user ON results(user_id, created);
"""


def db_path() -> Path:
    default = Path(__file__).resolve().parents[2] / "data" / "vidya.db"
    return Path(os.getenv("ACCOUNTS_DB", str(default)))


_ready: set[str] = set()


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if str(path) not in _ready:
        con.executescript(_SCHEMA)
        _ready.add(str(path))
    try:
        yield con
        con.commit()
    finally:
        con.close()


# ------------------------------------------------------------------ passwords and sessions
def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return salt, digest


def verify_password(password: str, salt: str, expected: str) -> bool:
    return hmac.compare_digest(hash_password(password, salt)[1], expected)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(con, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions(token_hash, user_id, expires) VALUES(?,?,?)",
                (_token_hash(token), user_id, time.time() + SESSION_DAYS * 86400))
    con.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
    return token


def user_for_token(token: str | None):
    if not token:
        return None
    with connect() as con:
        row = con.execute("SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
                          "WHERE s.token_hash = ? AND s.expires > ?", (_token_hash(token), time.time())).fetchone()
        return dict(row) if row else None


def end_session(token: str | None) -> None:
    if token:
        with connect() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


# ------------------------------------------------------------------ login lock-out
def is_locked(con, key: str) -> bool:
    row = con.execute("SELECT locked_until FROM login_failures WHERE key = ?", (key,)).fetchone()
    return bool(row and row["locked_until"] > time.time())


def record_failure(con, key: str) -> None:
    now = time.time()
    row = con.execute("SELECT * FROM login_failures WHERE key = ?", (key,)).fetchone()
    if not row or now - row["first"] > LOCK_SECONDS:
        con.execute("INSERT OR REPLACE INTO login_failures(key, count, first, locked_until) VALUES(?,?,?,0)", (key, 1, now))
        return
    count = row["count"] + 1
    locked = now + LOCK_SECONDS if count >= LOCK_AFTER else 0
    con.execute("UPDATE login_failures SET count = ?, locked_until = ? WHERE key = ?", (count, locked, key))


def clear_failures(con, key: str) -> None:
    con.execute("DELETE FROM login_failures WHERE key = ?", (key,))


# ------------------------------------------------------------------ classes
_CODE_CHARS = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1")


def new_class_code(con) -> str:
    while True:
        code = "".join(secrets.choice(_CODE_CHARS) for _ in range(6))
        if not con.execute("SELECT 1 FROM classes WHERE code = ?", (code,)).fetchone():
            return code


def public_user(u: dict | None):
    if not u:
        return None
    return dict(id=u["id"], username=u["username"], name=u["name"], role=u["role"], grade=u["grade"], language=u["language"])


def seed_demo_accounts() -> None:
    """Create one demo teacher and one demo student with random passwords, printed to the server console only."""
    with connect() as con:
        for username, name, role, grade in (("teacher_demo", "Demo Teacher", "teacher", None),
                                             ("student_demo", "Demo Student", "student", 7)):
            if con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                continue
            password = secrets.token_urlsafe(9)
            salt, digest = hash_password(password)
            con.execute("INSERT INTO users(username, name, role, salt, pw_hash, grade, language, created) VALUES(?,?,?,?,?,?,?,?)",
                        (username, name, role, salt, digest, grade, "en", time.time()))
            print(f"[Vidya Vertex] Demo {role} account created: username={username} password={password}")
