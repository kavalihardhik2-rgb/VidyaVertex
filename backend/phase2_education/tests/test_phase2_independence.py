"""PRD Phase 2 isolation: the Education backend starts and works while the Translation backend is stopped, and
features that need translation degrade to the source language with a clear message."""
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import LESSON

PHASE_DIR = Path(__file__).resolve().parents[1]
DOWN = "http://127.0.0.1:9"  # nothing listens on port 9


@pytest.fixture
def phase1_down(monkeypatch):
    from vidya_shared.settings import reset_settings
    monkeypatch.setenv("TRANSLATION_API_BASE_URL", DOWN)
    reset_settings()
    yield
    reset_settings()


@pytest.mark.real_phase1_client
def test_health_reports_translation_service_down(client, phase1_down):
    r = client.get("/health").json()
    assert r["service"] == "education" and r["translation_service"] == {"url": DOWN, "reachable": False}
    caps = client.get("/capabilities").json()["features"]
    assert caps["stem_topics"] and caps["simulations"] and caps["village_science"] and caps["explore3d"]


@pytest.mark.real_phase1_client
def test_bilingual_lesson_falls_back_to_one_language(client, fake, phase1_down):
    fake.queue.append(LESSON)
    r = client.post("/api/lessons/generate", json={"grade": 5, "subject": "Maths", "topic": "Fractions",
                                                  "language": "en", "secondary_language": "hi"})
    assert r.status_code == 200
    b = r.json()
    assert b["primary"]["lesson"]["title"] == "Fractions" and b["secondary"] is None
    assert any("translation service is not running" in w for w in b["meta"]["warnings"])


@pytest.mark.real_phase1_client
def test_translate_content_says_translation_is_unavailable(client, fake, phase1_down):
    r = client.post("/api/content/translate", json={"kind": "flashcards", "target_language": "kn",
                                                    "content": {"title": "F", "cards": [{"front": "Q", "back": "A"}]}})
    assert r.status_code == 503 and r.json()["error"]["code"] == "translation_unavailable"
    r = client.post("/api/models3d/dna/translate", json={"language": "kn"})
    assert r.status_code == 503


@pytest.mark.real_phase1_client
def test_local_stem_tools_need_neither_ai_nor_translation(client, phase1_down):
    assert client.get("/api/stem/catalogue").status_code == 200
    assert client.post("/api/stem/village/calculate", json={"topic": "Rainwater harvesting", "values": {}}).status_code == 200
    assert client.post("/api/stem/chem/balance", json={"equation": "H2 + O2 -> H2O"}).status_code == 200
    assert client.get("/api/models3d").status_code == 200


def test_ai_failure_in_one_feature_does_not_break_others(client, fake):
    fake.queue += ["bad", "bad again"]
    assert client.post("/api/quizzes/generate", json={"grade": 6, "subject": "Science", "topic": "Light",
                                                      "language": "en"}).status_code == 502
    assert client.get("/api/stem/topics/p_light").status_code == 200
    assert client.post("/api/stem/sims/projectile/run", json={"params": {}}).status_code == 200


def test_phase2_does_not_import_phase1_code():
    code = """
import sys
from fastapi.testclient import TestClient
from app.main import app
assert TestClient(app).get('/health').status_code == 200
assert not any('phase1_translation' in p for p in sys.path)
assert 'app.service' not in sys.modules and 'app.glossary' not in sys.modules
print('independent')
"""
    out = subprocess.run([sys.executable, "-c", code], cwd=PHASE_DIR, capture_output=True, text=True, timeout=60,
                         env={**__import__("os").environ, "TRANSLATION_API_BASE_URL": DOWN})
    assert out.returncode == 0 and "independent" in out.stdout, out.stderr[-2000:]
