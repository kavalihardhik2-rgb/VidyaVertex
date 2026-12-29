"""Vidya Vertex 3.0 content verification: statuses, automated checks, teacher review and role permissions.
Every permission is tested by calling the API directly, not through the frontend."""
import pytest
from fastapi.testclient import TestClient

from app.accounts import store
from app.review import store as review_store
from app.review.checks import run_checks

H = {"X-Requested-With": "vidya"}
BASE = "/api/content-review"

LESSON = {
    "title": "Friction",
    "learning_objectives": ["Explain friction"],
    "introduction": "Friction is a force that slows things down when two surfaces rub.",
    "sections": [{"heading": "What is friction?", "explanation": "Friction acts between surfaces. Rough surfaces have more friction."}],
    "examples": [{"title": "Bicycle brakes", "explanation": "Brake pads rub the wheel and slow the bicycle."}],
    "key_vocabulary": [{"term": "Friction", "meaning": "A force that opposes motion between surfaces."}],
    "summary": "Friction opposes motion. It can be useful or a nuisance.",
    "revision_questions": [{"question": "What does friction do?", "answer": "It opposes motion."}],
}


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "accounts.db"))
    store._ready.clear()
    review_store.reset_for_tests()
    monkeypatch.setattr(store, "ITERATIONS", 1000)
    yield
    store._ready.clear()
    review_store.reset_for_tests()


def client():
    from app.main import app
    return TestClient(app)


def register(c, username, role="student"):
    body = {"username": username, "password": "password123", "name": username.title(), "role": role}
    if role == "student":
        body["grade"] = 7
    assert c.post("/api/auth/register", json=body, headers=H).status_code == 200
    return c


@pytest.fixture
def school(db):
    """Teacher Rao with class 7A (students Kiran and Meena), teacher Iyer with class 7B (student Arun)."""
    rao, iyer = register(client(), "rao", "teacher"), register(client(), "iyer", "teacher")
    kiran, meena, arun = register(client(), "kiran"), register(client(), "meena"), register(client(), "arun")
    a = rao.post("/api/classes", json={"name": "7A"}, headers=H).json()
    b = iyer.post("/api/classes", json={"name": "7B"}, headers=H).json()
    for s, code in ((kiran, a["code"]), (meena, a["code"]), (arun, b["code"])):
        assert s.post("/api/classes/join", json={"code": code}, headers=H).status_code == 200
    class_a = rao.get("/api/classes").json()["classes"][0]["id"]
    class_b = iyer.get("/api/classes").json()["classes"][0]["id"]
    return dict(rao=rao, iyer=iyer, kiran=kiran, meena=meena, arun=arun, class_a=class_a, class_b=class_b)


def create(c, body=None, **kw):
    payload = {"kind": "lesson", "title": "Friction", "language": "en", "subject": "Physics", "grade": 7,
               "body": body if body is not None else LESSON} | kw
    r = c.post(f"{BASE}/items", json=payload, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def review(c, item_id, action, comment=None):
    return c.post(f"{BASE}/items/{item_id}/review", json={"action": action, "comment": comment}, headers=H)


def test_new_content_starts_unapproved_and_goes_through_each_status(school):
    item = create(school["rao"])
    assert item["status"] == "PENDING_TEACHER_REVIEW" and item["approved_version"] is None
    hist = school["rao"].get(f"{BASE}/items/{item['id']}/history").json()
    assert [r["status"] for r in hist["reviews"]] == ["AI_GENERATED", "AUTOMATED_CHECKS_COMPLETED", "PENDING_TEACHER_REVIEW"]
    assert hist["reviews"][1]["by"] == "Automated"
    checks = {c["id"]: c for c in item["checks"]["checks"]}
    assert checks["structure"]["result"] == "pass" and checks["meaning"]["result"] == "not_run"
    assert "not approval" in item["checks"]["note"]


def test_students_cannot_approve_or_open_the_review_queue(school):
    item = create(school["kiran"])
    assert review(school["kiran"], item["id"], "approve").status_code == 403
    assert school["kiran"].get(f"{BASE}/items", params={"scope": "review"}).status_code == 403
    # A student cannot approve even an item they own, and cannot assign it.
    assert school["kiran"].post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_a"]},
                                headers=H).status_code == 403


def test_teachers_review_only_their_own_students(school):
    item = create(school["kiran"])
    # Kiran's teacher sees it in the queue and can approve it.
    queue = school["rao"].get(f"{BASE}/items", params={"scope": "review"}).json()["items"]
    assert [i["id"] for i in queue] == [item["id"]] and queue[0]["owner_name"] == "Kiran"
    # Another teacher cannot see, review or read the history.
    assert school["iyer"].get(f"{BASE}/items", params={"scope": "review"}).json()["items"] == []
    assert school["iyer"].get(f"{BASE}/items/{item['id']}").status_code == 403
    assert review(school["iyer"], item["id"], "approve").status_code == 403
    assert school["iyer"].get(f"{BASE}/items/{item['id']}/history").status_code == 403
    assert review(school["rao"], item["id"], "approve").json()["status"] == "TEACHER_APPROVED"


def test_students_see_only_approved_content_assigned_to_their_class(school):
    rao, kiran, arun = school["rao"], school["kiran"], school["arun"]
    item = create(rao)
    # Not approved: cannot be assigned, and students cannot open it.
    r = rao.post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_a"]}, headers=H)
    assert r.status_code == 409
    assert kiran.get(f"{BASE}/items/{item['id']}").status_code == 403
    review(rao, item["id"], "approve")
    # A teacher cannot assign to someone else's class.
    assert rao.post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_b"]},
                    headers=H).status_code == 403
    assert rao.post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_a"]},
                    headers=H).status_code == 200
    seen = kiran.get(f"{BASE}/items/{item['id']}").json()
    assert seen["status"] == "TEACHER_APPROVED" and seen["body"]["title"] == "Friction" and "source_text" not in seen
    assert [i["id"] for i in kiran.get(f"{BASE}/items", params={"scope": "class"}).json()["items"]] == [item["id"]]
    # Arun is in another class.
    assert arun.get(f"{BASE}/items/{item['id']}").status_code == 403
    assert arun.get(f"{BASE}/items", params={"scope": "class"}).json()["items"] == []
    # Unassigning removes access.
    rao.delete(f"{BASE}/items/{item['id']}/assignments/{school['class_a']}", headers=H)
    assert kiran.get(f"{BASE}/items/{item['id']}").status_code == 403


def test_changing_approved_content_sends_it_back_for_review(school):
    rao, kiran = school["rao"], school["kiran"]
    item = create(rao)
    review(rao, item["id"], "approve")
    rao.post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_a"]}, headers=H)
    changed = LESSON | {"summary": "Friction always stops motion."}
    edited = rao.put(f"{BASE}/items/{item['id']}", json={"body": changed}, headers=H).json()
    assert edited["status"] == "PENDING_TEACHER_REVIEW" and edited["version"] == 2 and edited["approved_version"] == 1
    # Students keep the last approved version until the change is reviewed.
    assert kiran.get(f"{BASE}/items/{item['id']}").json()["body"]["summary"] == LESSON["summary"]
    review(rao, item["id"], "approve")
    assert kiran.get(f"{BASE}/items/{item['id']}").json()["body"]["summary"] == changed["summary"]
    hist = rao.get(f"{BASE}/items/{item['id']}/history").json()
    edit = next(r for r in hist["reviews"] if r["action"] == "edited")
    assert edit["changes"] == {"changed": ["summary"]} and len(hist["versions"]) == 2
    assert rao.get(f"{BASE}/items/{item['id']}/versions/1").json()["body"]["summary"] == LESSON["summary"]


def test_renaming_keeps_the_approval(school):
    rao = school["rao"]
    item = create(rao)
    review(rao, item["id"], "approve")
    r = rao.put(f"{BASE}/items/{item['id']}", json={"title": "Friction around us"}, headers=H).json()
    assert r["status"] == "TEACHER_APPROVED" and r["version"] == 1 and r["title"] == "Friction around us"


def test_rejecting_withdraws_content_from_students(school):
    rao, kiran = school["rao"], school["kiran"]
    item = create(rao)
    review(rao, item["id"], "approve")
    rao.post(f"{BASE}/items/{item['id']}/assignments", json={"class_id": school["class_a"]}, headers=H)
    assert review(rao, item["id"], "reject").status_code == 422  # a reason is required
    assert review(rao, item["id"], "reject", "Wrong example").json()["status"] == "REJECTED"
    assert kiran.get(f"{BASE}/items/{item['id']}").status_code == 403
    assert kiran.get(f"{BASE}/items", params={"scope": "class"}).json()["items"] == []


def test_correction_flow_and_comments(school):
    rao, kiran = school["rao"], school["kiran"]
    item = create(kiran)
    assert review(rao, item["id"], "request_correction").status_code == 422
    r = review(rao, item["id"], "request_correction", "Add a real-life example from the village.")
    assert r.json()["status"] == "NEEDS_CORRECTION"
    # The author fixes it; it goes back to the queue.
    fixed = kiran.put(f"{BASE}/items/{item['id']}", json={"body": LESSON | {"introduction": "Village carts slow down."}},
                      headers=H).json()
    assert fixed["status"] == "PENDING_TEACHER_REVIEW"
    assert review(rao, item["id"], "comment", "Looks better.").status_code == 200
    hist = kiran.get(f"{BASE}/items/{item['id']}/history").json()
    assert [r["action"] for r in hist["reviews"]][-2:] == ["submitted", "comment"]
    assert hist["reviews"][-1]["by"] == "Rao"


def test_structurally_broken_content_cannot_be_approved(school):
    rao = school["rao"]
    item = create(rao, body={"title": "Half a lesson"})
    assert any(c["id"] == "structure" and c["result"] == "fail" for c in item["checks"]["checks"])
    r = review(rao, item["id"], "approve")
    assert r.status_code == 409 and r.json()["error"]["code"] == "checks_failed"


def test_login_csrf_and_input_limits(school):
    anon = client()
    assert anon.get(f"{BASE}/items").status_code == 401
    assert anon.post(f"{BASE}/items", json={}, headers=H).status_code in (401, 422)
    rao = school["rao"]
    r = rao.post(f"{BASE}/items", json={"kind": "lesson", "title": "x", "language": "en", "body": LESSON})
    assert r.status_code == 403  # missing app header
    assert rao.post(f"{BASE}/items", json={"kind": "poem", "title": "x", "language": "en", "body": {}},
                    headers=H).status_code == 422
    assert rao.post(f"{BASE}/items", json={"kind": "lesson", "title": "x", "language": "xx", "body": LESSON},
                    headers=H).status_code == 422
    big = {"text": "a" * 310_000}
    assert rao.post(f"{BASE}/items", json={"kind": "explanation", "title": "x", "language": "en", "body": big},
                    headers=H).status_code == 422


def test_only_the_author_deletes_and_deleting_the_account_removes_content(school):
    rao, kiran = school["rao"], school["kiran"]
    item = create(kiran)
    assert rao.delete(f"{BASE}/items/{item['id']}", headers=H).status_code == 403
    kiran.post("/api/auth/delete", json={"password": "password123"}, headers=H)
    assert rao.get(f"{BASE}/items/{item['id']}").status_code == 404


# ------------------------------------------------------------------ automated checks
def test_quiz_answer_key_checks():
    quiz = {"title": "Q", "questions": [
        {"question": "1?", "options": ["a", "a", "b", "c"], "correct_index": 0, "explanation": "x"},
        {"question": "2?", "options": ["a", "b", "c", "d"], "correct_index": 1, "explanation": "x"}]}
    rep = run_checks("quiz", quiz, language="en")
    answers = next(c for c in rep["checks"] if c["id"] == "answers")
    assert answers["result"] == "warning" and "question 1 repeats" in answers["detail"]


def test_wrong_language_is_flagged():
    rep = run_checks("explanation", {"text": "Friction slows things down."}, language="kn")
    lang = next(c for c in rep["checks"] if c["id"] == "language")
    assert lang["result"] == "warning"
    ok = run_checks("explanation", {"text": "ಘರ್ಷಣೆ ಚಲನೆಯನ್ನು ವಿರೋಧಿಸುತ್ತದೆ."}, language="kn")
    assert next(c for c in ok["checks"] if c["id"] == "language")["result"] == "pass"


def test_numbers_and_coverage_are_compared_with_the_source():
    source = ("Friction is a force between two surfaces. Rough surfaces produce more friction than smooth surfaces. "
              "Friction produces heat. A bicycle at 5 m/s needs friction from the brakes to stop. Lubricants reduce "
              "friction between moving machine parts, and ball bearings reduce friction in wheels.")
    rep = run_checks("explanation", {"text": "A bicycle at 50 m/s stops quickly because friction from brakes is strong "
                                             "between surfaces."}, language="en", source_text=source)
    by_id = {c["id"]: c for c in rep["checks"]}
    assert by_id["unsupported_numbers"]["result"] == "warning" and "50" in by_id["unsupported_numbers"]["detail"]
    assert by_id["source_alignment"]["result"] in ("pass", "warning")


def test_long_sentences_are_flagged_for_young_classes():
    long = " ".join(["This sentence keeps going with many words about energy and motion and force"] * 3) + "."
    text = ". ".join([long] * 4)
    rep = run_checks("explanation", {"text": text}, language="en", grade=4)
    assert next(c for c in rep["checks"] if c["id"] == "grade_level")["result"] == "warning"


# ------------------------------------------------------------------ glossary editing (needs the Translation module)
def test_glossary_routes_need_the_translation_module_and_a_teacher(school):
    # In the Education-only app the Translation module is not loaded: the routes say so instead of failing.
    r = school["rao"].get(f"{BASE}/glossary")
    assert r.status_code in (200, 503)
    if r.status_code == 503:
        assert r.json()["error"]["code"] == "translation_module_unavailable"
    body = {"term": "friction", "subject": "physics", "language": "kn", "text": "ಘರ್ಷಣೆ", "status": "reviewed"}
    assert school["kiran"].put(f"{BASE}/glossary", json=body, headers=H).status_code == 403
    assert school["kiran"].get(f"{BASE}/translation-reports").status_code == 403
    assert client().get(f"{BASE}/glossary").status_code == 401


def test_teacher_glossary_edit_works_in_the_unified_server(tmp_path):
    """In the unified server the Translation module is loaded: a teacher's reviewed term is saved and listed."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    code = r"""
from fastapi.testclient import TestClient
from app.accounts import store
store.ITERATIONS = 1000
from app.unified_main import app
H = {"X-Requested-With": "vidya"}
t = TestClient(app)
assert t.post("/api/auth/register", json={"username": "rao", "password": "password123", "name": "Mrs Rao",
              "role": "teacher"}, headers=H).status_code == 200
r = t.put("/api/content-review/glossary", json={"term": "friction", "subject": "physics", "language": "kn",
          "text": "ಘರ್ಷಣೆ", "status": "reviewed"}, headers=H)
assert r.status_code == 200 and r.json()["reviewed"] is True, r.text
g = t.get("/api/content-review/glossary?language=kn").json()
e = next(x for x in g["entries"] if x["term"] == "friction")
assert e["targets"]["kn"] == {"text": "ಘರ್ಷಣೆ", "reviewed": True, "reviewed_by": "Mrs Rao"}
assert {c["term"] for c in g["core_terms"]} >= {"friction", "respiration"}
assert t.get("/api/content-review/translation-reports").status_code == 200
print("ok")
"""
    env = dict(os.environ, ACCOUNTS_DB=str(tmp_path / "a.db"), GLOSSARY_OVERRIDES_FILE=str(tmp_path / "g.json"),
               TRANSLATION_FEEDBACK_FILE=str(tmp_path / "f.jsonl"), PYTHONIOENCODING="utf-8")
    res = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1], capture_output=True,
                         text=True, timeout=120, env=env)
    assert res.returncode == 0 and res.stdout.strip().endswith("ok"), res.stderr[-2000:]
