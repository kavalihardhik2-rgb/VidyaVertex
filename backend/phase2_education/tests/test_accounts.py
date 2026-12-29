"""Teacher and student accounts: hashing, sessions, CSRF header, lock-out, roles, classes and progress."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.accounts import store

H = {"X-Requested-With": "vidya"}


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "accounts.db"))
    store._ready.clear()
    monkeypatch.setattr(store, "ITERATIONS", 1000)  # keep tests fast; the real value is 600,000
    yield tmp_path / "accounts.db"
    store._ready.clear()


def new_client():
    from app.main import app
    return TestClient(app)


def register(c, username, role="student", grade=7, password="password123"):
    body = {"username": username, "password": password, "name": username.title(), "role": role}
    if role == "student":
        body["grade"] = grade
    return c.post("/api/auth/register", json=body, headers=H)


def test_register_login_me_logout(db):
    c = new_client()
    r = register(c, "asha")
    assert r.status_code == 200 and r.json()["user"]["role"] == "student"
    assert c.get("/api/auth/me").json()["user"]["username"] == "asha"
    assert c.post("/api/auth/logout", headers=H).status_code == 200
    assert c.get("/api/auth/me").json()["user"] is None
    assert c.post("/api/auth/login", json={"username": "ASHA", "password": "password123"}, headers=H).status_code == 200
    assert c.get("/api/auth/me").json()["user"]["username"] == "asha"


def test_passwords_and_tokens_are_not_stored_in_plain_text(db):
    c = new_client()
    register(c, "ravi", password="secret-pass-99")
    con = sqlite3.connect(db)
    row = con.execute("SELECT salt, pw_hash FROM users").fetchone()
    assert "secret-pass-99" not in row[1] and len(row[0]) == 32
    token = c.cookies.get("vidya_session")
    assert con.execute("SELECT COUNT(*) FROM sessions WHERE token_hash = ?", (token,)).fetchone()[0] == 0


def test_cookie_flags(db):
    c = new_client()
    r = register(c, "flags")
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_csrf_header_required(db):
    c = new_client()
    r = c.post("/api/auth/register", json={"username": "x_user", "password": "password123", "name": "X", "role": "teacher"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_check_failed"


@pytest.mark.parametrize("body,status", [
    ({"username": "ab", "password": "password123", "name": "A", "role": "student", "grade": 5}, 422),
    ({"username": "good_name", "password": "short", "name": "A", "role": "student", "grade": 5}, 422),
    ({"username": "bad name!", "password": "password123", "name": "A", "role": "student", "grade": 5}, 422),
    ({"username": "nograde", "password": "password123", "name": "A", "role": "student"}, 422),
    ({"username": "admin1", "password": "password123", "name": "A", "role": "admin"}, 422),
])
def test_register_validation(db, body, status):
    assert new_client().post("/api/auth/register", json=body, headers=H).status_code == status


def test_duplicate_username(db):
    c = new_client()
    register(c, "dup")
    assert register(new_client(), "dup").status_code == 409


def test_wrong_password_and_lockout(db):
    c = new_client()
    register(c, "lockme")
    c.post("/api/auth/logout", headers=H)
    for _ in range(store.LOCK_AFTER):
        assert c.post("/api/auth/login", json={"username": "lockme", "password": "nope-nope"}, headers=H).status_code == 401
    r = c.post("/api/auth/login", json={"username": "lockme", "password": "password123"}, headers=H)
    assert r.status_code == 429 and r.json()["error"]["code"] == "locked"


def test_roles_classes_and_progress(db):
    teacher, student, other = new_client(), new_client(), new_client()
    register(teacher, "mrs_rao", role="teacher")
    register(student, "kiran", grade=6)
    register(other, "meena", grade=6)
    # Students cannot create classes or see the teacher view.
    assert student.post("/api/classes", json={"name": "7A"}, headers=H).status_code == 403
    assert student.get("/api/classes").status_code == 403
    # Teachers cannot join classes.
    code = teacher.post("/api/classes", json={"name": "Class 6 A"}, headers=H).json()["code"]
    assert len(code) == 6
    assert teacher.post("/api/classes/join", json={"code": code}, headers=H).status_code == 403
    # Joining with a wrong code fails clearly.
    assert student.post("/api/classes/join", json={"code": "ZZZZZZ"}, headers=H).status_code == 404
    assert student.post("/api/classes/join", json={"code": code.lower()}, headers=H).json()["class_name"] == "Class 6 A"
    assert student.get("/api/me/class").json()["class_info"]["teacher"] == "Mrs_Rao"
    # Progress: one weak result shows up for the teacher.
    student.post("/api/progress", json={"kind": "stem_practice", "topic": "Gravity", "score": 1, "total": 5}, headers=H)
    student.post("/api/progress", json={"kind": "village_check", "topic": "Rainwater harvesting", "score": 1, "total": 1}, headers=H)
    assert student.post("/api/progress", json={"kind": "quiz", "topic": "X", "score": 6, "total": 5}, headers=H).status_code == 422
    cls = teacher.get("/api/classes").json()["classes"][0]
    s = cls["students"][0]
    assert s["username"] == "kiran" and s["attempts"] == 2 and s["percent"] == 33 and s["needs_help"] == ["Gravity"]
    # A student who did not join is not visible, and a student cannot read another student's progress.
    assert all(x["username"] != "meena" for x in cls["students"])
    assert other.get("/api/progress").json()["results"] == []
    # Not logged in.
    assert new_client().get("/api/progress").status_code == 401


def test_teacher_cannot_delete_another_teachers_class(db):
    a, b = new_client(), new_client()
    register(a, "teacher_a", role="teacher")
    register(b, "teacher_b", role="teacher")
    cid = a.post("/api/classes", json={"name": "Mine"}, headers=H).json()["id"]
    assert b.delete(f"/api/classes/{cid}", headers=H).status_code == 404
    assert a.delete(f"/api/classes/{cid}", headers=H).status_code == 200


def test_change_password_and_delete_account(db):
    c = new_client()
    register(c, "gone")
    assert c.post("/api/auth/password", json={"current_password": "wrong-one", "new_password": "newpassword1"}, headers=H).status_code == 401
    assert c.post("/api/auth/password", json={"current_password": "password123", "new_password": "newpassword1"}, headers=H).status_code == 200
    c.post("/api/progress", json={"kind": "quiz", "topic": "T", "score": 1, "total": 2}, headers=H)
    assert c.post("/api/auth/delete", json={"password": "password123"}, headers=H).status_code == 401
    assert c.post("/api/auth/delete", json={"password": "newpassword1"}, headers=H).status_code == 200
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 0
    assert c.get("/api/auth/me").json()["user"] is None


def test_real_iteration_count_is_strong():
    assert store.ITERATIONS >= 600_000


def test_class_code_can_be_revoked_and_guessing_is_limited(db):
    teacher, student, late = new_client(), new_client(), new_client()
    register(teacher, "t_codes", role="teacher")
    register(student, "s_codes")
    register(late, "s_late")
    cls = teacher.post("/api/classes", json={"name": "Revoke"}, headers=H).json()
    assert student.post("/api/classes/join", json={"code": cls["code"]}, headers=H).status_code == 200
    fresh = teacher.post(f"/api/classes/{cls['id']}/code", headers=H).json()["code"]
    assert fresh != cls["code"]
    assert late.post("/api/classes/join", json={"code": cls["code"]}, headers=H).status_code == 404  # old code revoked
    assert late.post("/api/classes/join", json={"code": fresh}, headers=H).status_code == 200
    assert teacher.get("/api/classes").json()["classes"][0]["students"].__len__() == 2  # existing members stay
    other = new_client()
    register(other, "t_other", role="teacher")
    assert other.post(f"/api/classes/{cls['id']}/code", headers=H).status_code == 404
    guesser = new_client()
    register(guesser, "s_guess")
    for _ in range(store.LOCK_AFTER):
        assert guesser.post("/api/classes/join", json={"code": "ZZZZZZ"}, headers=H).status_code in (404, 429)
    assert guesser.post("/api/classes/join", json={"code": fresh}, headers=H).status_code == 429
