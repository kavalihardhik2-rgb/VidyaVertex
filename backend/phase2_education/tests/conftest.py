"""Test fixtures. FakeProvider is a TEST DOUBLE ONLY: it lets us test request validation, registry gating,
JSON validation/retry and response shapes without an API key. It is never used by the running app."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402,F401  (puts backend/shared on the path and loads this phase's settings)
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"):
    os.environ.pop(k, None)
os.environ["RATE_LIMIT_PER_MINUTE"] = "10000"

from fastapi.testclient import TestClient  # noqa: E402

from vidya_shared.settings import reset_settings  # noqa: E402
from vidya_shared.llm import set_provider_override  # noqa: E402
from vidya_shared.llm.base import LLMResult  # noqa: E402


class FakeProvider:
    name = "fake-test-double"
    model = "fake-model"

    def __init__(self):
        self.calls: list[dict] = []
        self.queue: list[str] = []
        self.responder = None

    async def complete(self, system, messages, max_tokens=None, temperature=0.4, json_output=False):
        self.calls.append({"system": system, "messages": messages, "json": json_output})
        if self.queue:
            text = self.queue.pop(0)
        elif self.responder:
            text = self.responder(system, messages)
        else:
            text = "{}"
        if not isinstance(text, str):
            text = json.dumps(text, ensure_ascii=False)
        return LLMResult(text=text, provider=self.name, model=self.model)


@pytest.fixture
def fake():
    reset_settings()
    f = FakeProvider()
    set_provider_override(f)
    yield f
    set_provider_override(None)


@pytest.fixture(autouse=True)
def phase1_double(monkeypatch, request):
    """TEST DOUBLE for the Translation backend (Phase 1). The Education service calls Phase 1 over HTTP; in these unit
    tests the call is answered in-process by the fake AI provider, the same way Phase 1 would ask its provider.
    Tests marked `real_phase1_client` keep the real HTTP client (used to test 'Phase 1 is down')."""
    if request.node.get_closest_marker("real_phase1_client"):
        yield
        return
    from vidya_shared.errors import AppError
    from vidya_shared.llm import extract_json, get_provider
    from vidya_shared.llm.base import ChatMessage
    from app.services import translation_client

    async def fake_post(path, body):
        if path != "/translate/structured":
            raise AppError("not_emulated", f"Phase 1 double does not emulate {path}", 500)
        res = await get_provider().complete(f"Translate every human-readable string value (Phase 1 double, "
                                            f"target={body['target_language']}, grade={body['grade']})",
                                            [ChatMessage("user", json.dumps(body["data"], ensure_ascii=False))])
        try:
            content = extract_json(res.text)
        except ValueError:
            raise AppError("translation_mismatch", "The translation came back with a different structure: "
                           "it was not valid JSON. Please try again.", 502)
        return {"language": body["target_language"], "content": content,
                "meta": {"provider": res.provider, "model": res.model, "language_status": {}, "warnings": []}}

    monkeypatch.setattr(translation_client, "_post", fake_post)
    yield


def pytest_configure(config):
    config.addinivalue_line("markers", "real_phase1_client: use the real HTTP client to Phase 1 (no test double)")


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


LESSON = {
    "title": "Fractions", "learning_objectives": ["Understand halves"], "introduction": "Sharing a roti.",
    "sections": [{"heading": "What is a fraction", "explanation": "A part of a whole."}],
    "examples": [{"title": "Pizza", "explanation": "1 of 4 slices is 1/4."}],
    "key_vocabulary": [{"term": "Numerator", "meaning": "Top number"}], "summary": "Fractions are parts.",
    "revision_questions": [{"question": "What is 1/2?", "answer": "One half"}], "teacher_notes": "Use paper folding.",
}
