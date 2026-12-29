"""Generic 3D challenge engine: the same code runs discover, match and quiz rounds on every model, checks answers on
the server and records progress once, only for a completed, checked round."""
import pytest

from app import models3d
from app.models3d import challenges

H = {"X-Requested-With": "vidya"}


@pytest.mark.parametrize("model_id", [m["id"] for m in models3d.catalogue()])
@pytest.mark.parametrize("mode", ["discover", "match", "quiz"])
def test_every_mode_works_on_every_model(client, model_id, mode):
    m = models3d.get_model(model_id)
    r = client.post(f"/api/models3d/{model_id}/challenges", json={"mode": mode})
    assert r.status_code == 200, r.text
    rnd = r.json()
    if mode == "discover":
        right = [it["find"] for it in rnd["items"]]
    elif mode == "match":
        by_text = {o["text"]: o["id"] for o in rnd["options"]}
        insight = {h["id"]: h["insight"][:300] for h in m["hotspots"]}
        right = [by_text[insight[it["part"]]] for it in rnd["items"]]
    else:
        right = [m["questions"][it["question_index"]]["answer"] for it in rnd["items"]]
    ok = client.post(f"/api/models3d/{model_id}/challenges/check", json={"round": rnd["round"], "answers": right}).json()
    assert ok["score"] == ok["total"] == len(rnd["items"]) > 0
    # A round is checked once; a second round with every answer changed (a different option index for quiz items,
    # an unknown id otherwise) must score below full marks.
    rnd2 = client.post(f"/api/models3d/{model_id}/challenges", json={"mode": mode}).json()
    wrong = ["nope"] * len(rnd2["items"]) if mode != "quiz" else [
        (m["questions"][it["question_index"]]["answer"] + 1) % 3 for it in rnd2["items"]]
    bad = client.post(f"/api/models3d/{model_id}/challenges/check", json={"round": rnd2["round"], "answers": wrong}).json()
    assert bad["score"] < bad["total"]


def test_tampered_or_foreign_rounds_are_rejected(client):
    rnd = client.post("/api/models3d/dna/challenges", json={"mode": "discover"}).json()
    body, sig = rnd["round"].split(".")
    forged = body[:-2] + ("AA" if body[-2:] != "AA" else "BB") + "." + sig
    r = client.post("/api/models3d/dna/challenges/check", json={"round": forged, "answers": [1] * len(rnd["items"])})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_round"
    r = client.post("/api/models3d/water-molecule/challenges/check", json={"round": rnd["round"], "answers": [1] * len(rnd["items"])})
    assert r.status_code == 422
    r = client.post("/api/models3d/dna/challenges/check", json={"round": rnd["round"], "answers": []})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_answers"


def test_translated_texts_change_display_not_answers(client):
    m = models3d.get_model("animal-cell")
    texts = {h["id"]: {"label": "[kn] " + h["label"], "insight": "[kn] " + h["insight"]} for h in m["hotspots"]}
    rnd = client.post("/api/models3d/animal-cell/challenges", json={"mode": "match", "texts": texts}).json()
    assert all(o["text"].startswith("[kn] ") for o in rnd["options"])
    assert all(it["label"].startswith("[kn] ") for it in rnd["items"])


def test_progress_recorded_once_only_after_checking(client, tmp_path, monkeypatch):
    from app.accounts import store
    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "a.db"))
    monkeypatch.setattr(store, "ITERATIONS", 1000)
    store._ready.clear()
    client.post("/api/auth/register", json={"username": "kid1", "password": "password123", "name": "Kid", "role": "student",
                                            "grade": 6}, headers=H)
    rnd = client.post("/api/models3d/dna/challenges", json={"mode": "discover"}, headers=H).json()
    assert client.get("/api/progress").json()["results"] == []  # starting a round records nothing
    answers = [it["find"] for it in rnd["items"]]
    first = client.post("/api/models3d/dna/challenges/check", json={"round": rnd["round"], "answers": answers}, headers=H).json()
    again = client.post("/api/models3d/dna/challenges/check", json={"round": rnd["round"], "answers": answers}, headers=H)
    assert first["recorded"] is True and again.status_code == 409 and again.json()["error"]["code"] == "round_used"
    rows = client.get("/api/progress").json()["results"]
    assert len(rows) == 1 and rows[0]["kind"] == "model_challenge" and rows[0]["score"] == rows[0]["total"]
    store._ready.clear()


def test_gamification_profile_uses_verified_model_challenges(client, tmp_path, monkeypatch):
    from app.accounts import store

    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "gamification.db"))
    monkeypatch.setattr(store, "ITERATIONS", 1000)
    store._ready.clear()

    assert client.get("/api/gamification/profile").status_code == 401
    client.post("/api/auth/register", json={
        "username": "player1", "password": "password123", "name": "Player",
        "role": "student", "grade": 7,
    }, headers=H)
    rnd = client.post("/api/models3d/dna/challenges", json={"mode": "discover"}, headers=H).json()
    checked = client.post("/api/models3d/dna/challenges/check", json={
        "round": rnd["round"], "answers": [item["find"] for item in rnd["items"]],
    }, headers=H).json()
    assert checked["recorded"] is True

    profile = client.get("/api/gamification/profile").json()
    assert profile["experience"] == checked["score"] * 10
    assert profile["challenges_completed"] == 1
    assert profile["badges"][0]["earned"] is True
    assert profile["badges"][2]["earned"] is (checked["score"] == checked["total"])
    assert profile["characters"][0]["unlocked"] is True
    assert profile["next_level_experience"] == profile["level"] * 100

    store._ready.clear()


def test_gamification_profile_counts_stem_practice(client, tmp_path, monkeypatch):
    from app.accounts import store

    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "gamification_stem.db"))
    monkeypatch.setattr(store, "ITERATIONS", 1000)
    store._ready.clear()

    client.post("/api/auth/register", json={
        "username": "player2", "password": "password123", "name": "Player",
        "role": "student", "grade": 8,
    }, headers=H)
    assert client.post("/api/progress", json={"kind": "stem_practice", "topic": "Gravity", "score": 5, "total": 5},
                       headers=H).status_code == 200
    assert client.post("/api/progress", json={"kind": "village_check", "topic": "Solar", "score": 1, "total": 1},
                       headers=H).status_code == 200

    profile = client.get("/api/gamification/profile").json()
    assert profile["experience"] == 60
    assert profile["stem"] == {"experience": 60, "rounds": 1, "perfect_rounds": 1, "topics": 1, "village_correct": 1}
    earned = {badge["id"] for badge in profile["badges"] if badge["earned"]}
    assert {"lab-starter", "sharp-mind"} <= earned
    assert "first-model" not in earned

    store._ready.clear()


def test_round_expiry(monkeypatch):
    m = models3d.get_model("dna")
    rnd = challenges.new_round(m, "quiz")
    import time as t
    real = t.time
    monkeypatch.setattr(challenges.time, "time", lambda: real() + challenges.ROUND_SECONDS + 5)
    with pytest.raises(Exception) as e:
        challenges.check_round(m, rnd["round"], [0] * len(rnd["items"]))
    assert "expired" in str(e.value)


def test_round_cannot_be_peeked_then_resubmitted(client):
    # Checking returns the correct answers, so a round may be checked only once, whoever checks it.
    rnd = client.post("/api/models3d/dna/challenges", json={"mode": "discover"}).json()
    peek = client.post("/api/models3d/dna/challenges/check", json={"round": rnd["round"], "answers": ["x"] * len(rnd["items"])})
    assert peek.status_code == 200
    answers = [r["expected"] for r in peek.json()["results"]]
    resubmit = client.post("/api/models3d/dna/challenges/check", json={"round": rnd["round"], "answers": answers}, headers=H)
    assert resubmit.status_code == 409 and resubmit.json()["error"]["code"] == "round_used"
