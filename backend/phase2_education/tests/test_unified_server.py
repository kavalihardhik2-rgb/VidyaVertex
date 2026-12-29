"""Integration smoke tests for the one-process education and translation server."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


PHASE_DIR = Path(__file__).resolve().parents[1]


def test_unified_app_registers_translation_and_uses_in_process_service():
    code = r"""
import asyncio
from fastapi.testclient import TestClient
from app.unified_main import app
from app.services import translation_client
from phase1_translation.app import service as translation_service

client = TestClient(app)
assert client.get("/api/translation/capabilities").status_code == 200
assert client.get("/api/translation/health").status_code == 200
assert client.get("/api/health").json()["translation_service"] == {
    "url": "in-process", "reachable": True
}
assert client.get("/api/stem/catalogue").status_code == 200
assert client.get("/api/models3d").status_code == 200
assert client.get("/api/gamification/profile").status_code == 401

from phase1_translation.app import routes as translation_routes

async def structured(data, target_language, grade=8, allow_untested=False):
    return {"language": target_language, "content": data,
            "meta": {"provider": "test", "model": "test", "language_status": {}, "warnings": []}}

translation_routes.translate_structured = structured
translated = client.post("/api/translation/translate/structured", json={
    "data": {"title": "A lesson", "answer_index": 1}, "target_language": "hi"
})
assert translated.status_code == 200 and translated.json()["content"]["answer_index"] == 1

async def translated(text, source, target, **context):
    return {"translated_text": "नमस्ते"}

translation_service.translate_text = translated
assert asyncio.run(translation_client.translate_text("hello", "en", "hi"))["translated_text"] == "नमस्ते"
"""
    env = os.environ.copy()
    for key in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"):
        env.pop(key, None)
    env["VIDYA_UNIFIED_SERVER"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=PHASE_DIR,
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    assert result.returncode == 0, result.stderr[-3000:]
