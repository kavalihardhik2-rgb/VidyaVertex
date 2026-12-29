import json
import copy
import io

import httpx
import pytest

from tests.conftest import LESSON


# ---------- static endpoints ----------
def test_health_reports_unconfigured_ai(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ai"]["configured"] is False


def test_languages_registry_shape(client):
    data = client.get("/api/languages").json()
    codes = [l["code"] for l in data["languages"]]
    for c in ["en", "hi", "kn", "te", "ta", "mni", "fr", "ar"]:
        assert c in codes
    caps = {"text_translation", "speech_to_text", "text_to_speech", "pronunciation", "offline_saved_content",
            "offline_generation", "ai_generation", "language_detection", "glossary"}
    for lang in data["languages"]:
        assert set(lang["capabilities"]) == caps
        assert lang["capabilities"]["offline_generation"] == "unavailable"
        assert all(v != "verified" for v in lang["capabilities"].values()), "nothing is verified without human review"


def test_catalogue_has_all_groups(client):
    data = client.get("/api/catalogue").json()
    names = {g["name"] for g in data["subject_groups"]}
    assert {"Languages", "Mathematics", "Science", "Social Science", "Commerce",
            "Computer Science and Technology", "Other Subjects"} <= names
    assert [lvl["classes"] for lvl in data["academic_levels"]] == [[1, 2, 3, 4, 5], [6, 7, 8], [9, 10], [11, 12]]


# ---------- lessons ----------
def lesson_req(**kw):
    base = {"grade": 5, "subject": "Mathematics", "topic": "Fractions", "language": "en", "difficulty": "easy"}
    base.update(kw)
    return base


def test_bilingual_lesson(client, fake):
    hi = copy.deepcopy(LESSON)
    hi["title"] = "भिन्न"
    fake.queue += [LESSON, hi]
    r = client.post("/api/lessons/generate", json=lesson_req(secondary_language="hi"))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["primary"]["lesson"]["title"] == "Fractions"
    assert b["secondary"]["language"] == "hi" and b["secondary"]["lesson"]["title"] == "भिन्न"
    prompt = fake.calls[0]["messages"][0].content
    assert "Class 5 (Primary School)" in prompt and "Fractions" in prompt


def test_custom_subject_lesson(client, fake):
    fake.queue.append(LESSON)
    r = client.post("/api/lessons/generate", json=lesson_req(subject="Indian Classical Music", topic="Ragas",
                                                             chapter="Basics", grade=8))
    assert r.status_code == 200
    prompt = fake.calls[0]["messages"][0].content
    assert "Indian Classical Music" in prompt and "Ragas" in prompt and "Chapter: Basics" in prompt


def test_lesson_secondary_failure_is_partial_success(client, fake):
    fake.queue += [LESSON, "bad", "bad again"]
    r = client.post("/api/lessons/generate", json=lesson_req(secondary_language="te"))
    assert r.status_code == 200
    assert r.json()["secondary"] is None
    assert any("could not be created" in w for w in r.json()["meta"]["warnings"])


def test_lesson_validation(client, fake):
    assert client.post("/api/lessons/generate", json=lesson_req(grade=0)).status_code == 422
    assert client.post("/api/lessons/generate", json=lesson_req(topic="   ")).status_code == 422
    assert client.post("/api/lessons/generate", json=lesson_req(secondary_language="en")).status_code == 422


def test_lesson_refine(client, fake):
    changed = dict(LESSON, title="Fractions (simpler)")
    fake.queue.append(changed)
    r = client.post("/api/lessons/refine", json={"lesson": LESSON, "instruction": "Make it simpler",
                                                 "context": lesson_req()})
    assert r.status_code == 200 and r.json()["lesson"]["title"] == "Fractions (simpler)"


# ---------- worksheets / quizzes / flashcards ----------
def test_worksheet_mcq_answer_must_match_option(client, fake):
    bad = {"title": "W", "instructions": "Answer", "questions": [
        {"type": "mcq", "question": "2+2?", "options": ["3", "4", "5"], "answer": "four", "explanation": ""}]}
    good = {"title": "W", "instructions": "Answer", "questions": [
        {"type": "mcq", "question": "2+2?", "options": ["3", "4", "5"], "answer": "4", "explanation": "Add"},
        {"type": "true_false", "question": "1>0", "answer": "True"}]}
    fake.queue += [bad, good]
    r = client.post("/api/worksheets/generate", json=lesson_req(num_questions=2, question_types=["mcq", "true_false"]))
    assert r.status_code == 200, r.text
    qs = r.json()["worksheet"]["questions"]
    assert qs[1]["options"] == ["True", "False"]
    assert len(fake.calls) == 2  # first reply rejected by validation and retried


def test_worksheet_without_answer_key(client, fake):
    fake.queue.append({"title": "W", "instructions": "i", "questions": [
        {"type": "short_answer", "question": "Why?", "answer": "Because", "explanation": "x"}]})
    r = client.post("/api/worksheets/generate", json=lesson_req(num_questions=1, include_answer_key=False))
    q = r.json()["worksheet"]["questions"][0]
    assert q["answer"] == "" and q["explanation"] == ""
    assert any("Asked for 1" in w for w in r.json()["meta"]["warnings"]) is False


def test_quiz_with_focus_concepts(client, fake):
    fake.queue.append({"title": "Q", "questions": [
        {"question": "1/2 of 4?", "options": ["1", "2", "3", "4"], "correct_index": 1, "explanation": "4÷2",
         "concept": "fraction of a number"}]})
    r = client.post("/api/quizzes/generate", json=lesson_req(num_questions=1, difficulty="hard",
                                                            focus_concepts=["equivalent fractions"]))
    assert r.status_code == 200 and r.json()["difficulty"] == "hard"
    assert "equivalent fractions" in fake.calls[0]["messages"][0].content


def test_flashcards_from_source_text(client, fake):
    fake.queue.append({"title": "F", "cards": [{"front": "Photosynthesis?", "back": "Plants make food"}]})
    r = client.post("/api/flashcards/generate", json=lesson_req(subject="Biology", topic="Plants", num_cards=1,
                                                               source_text="Plants make food using sunlight."))
    assert r.status_code == 200
    assert "Plants make food using sunlight." in fake.calls[0]["messages"][0].content


def test_content_translate(client, fake):
    fake.queue.append({"title": "ಫ್ಲ್ಯಾಶ್", "cards": [{"front": "ಪ್ರಶ್ನೆ", "back": "ಉತ್ತರ"}]})
    r = client.post("/api/content/translate", json={"kind": "flashcards", "target_language": "kn", "grade": 6,
                                                    "content": {"title": "F", "cards": [{"front": "Q", "back": "A"}]}})
    assert r.status_code == 200 and r.json()["content"]["cards"][0]["back"] == "ಉತ್ತರ"
    assert client.post("/api/content/translate", json={"kind": "nope", "target_language": "kn",
                                                       "content": {}}).status_code == 422


# ---------- assistant ----------
def test_assistant(client, fake):
    fake.queue += [json.dumps({"in_scope": True}), "Gravity pulls things down."]
    r = client.post("/api/assistant/chat", json={"messages": [{"role": "user", "content": "What is gravity?"}],
                                                 "grade": 3, "subject": "Physics", "language": "te"})
    assert r.status_code == 200 and r.json()["reply"] == "Gravity pulls things down."
    assert "Class 3" in fake.calls[-1]["system"] and "Telugu" in fake.calls[-1]["system"]
    r = client.post("/api/assistant/chat", json={"messages": [{"role": "assistant", "content": "hi"}],
                                                 "grade": 3, "language": "te"})
    assert r.status_code == 422


# ---------- summariser ----------
PARA = ("Photosynthesis is the process by which green plants make their own food. They use sunlight, water and "
        "carbon dioxide. Chlorophyll in the leaves absorbs light energy. Oxygen is released as a by-product. ")


def test_summarize_text(client, fake):
    fake.queue.append("## Photosynthesis\nPlants make food using sunlight.")
    r = client.post("/api/summarize/text", json={"text": PARA, "format": "short", "output_language": "kn", "grade": 5})
    assert r.status_code == 200
    b = r.json()
    assert b["summary_markdown"].startswith("## Photosynthesis") and b["source_stats"]["chunks"] == 1
    prompt = fake.calls[0]["messages"][0].content
    assert "Kannada" in prompt and "Class 5" in prompt and "ONLY information found in the supplied source" in prompt


def test_summarize_too_short(client, fake):
    assert client.post("/api/summarize/text", json={"text": "Too short", "format": "short"}).status_code == 422


def test_summarize_long_text_uses_map_reduce(client, fake, monkeypatch):
    fake.responder = lambda system, messages: "notes"
    long_text = "\n\n".join(f"## Section {i}\n" + PARA * 20 for i in range(12))  # ~ 80k chars
    r = client.post("/api/summarize/text", json={"text": long_text, "format": "revision_notes"})
    assert r.status_code == 200
    chunks = r.json()["source_stats"]["chunks"]
    assert chunks > 1
    assert len(fake.calls) == chunks + 1  # one call per chunk + final combine


@pytest.mark.parametrize("fmt", ["short", "detailed", "key_points", "definitions", "revision_notes"])
def test_all_summary_formats_accepted(client, fake, fmt):
    fake.queue.append("ok summary")
    assert client.post("/api/summarize/text", json={"text": PARA, "format": fmt}).status_code == 200


# ---------- export ----------
def test_export_docx(client):
    r = client.post("/api/export/docx", json={"title": "Notes", "markdown": "## Head\n- **Bold** point\n1. one"})
    assert r.status_code == 200 and r.content[:2] == b"PK"
    import docx

    d = docx.Document(io.BytesIO(r.content))
    texts = [p.text for p in d.paragraphs]
    assert "Head" in texts and "Bold point" in texts


# ---------- provider adapters (HTTP shape) ----------
@pytest.mark.anyio
async def test_anthropic_adapter_request_shape(monkeypatch):
    from vidya_shared.llm.base import ChatMessage
    from vidya_shared.llm.providers import AnthropicProvider

    seen = {}

    def handler(request: httpx.Request):
        seen["headers"] = request.headers
        seen["body"] = request.read()
        return httpx.Response(200, json={"content": [{"type": "text", "text": "hi"}], "model": "m",
                                         "stop_reason": "end_turn"})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler)))
    p = AnthropicProvider("k", "m", "https://api.anthropic.com/v1/messages", 5, 100)
    res = await p.complete("sys", [ChatMessage("user", "hello")])
    assert res.text == "hi" and seen["headers"]["x-api-key"] == "k"
    assert b'"system":"sys"' in seen["body"].replace(b" ", b"")


@pytest.mark.anyio
async def test_provider_errors_are_friendly(monkeypatch):
    from vidya_shared.errors import ProviderError
    from vidya_shared.llm.base import ChatMessage
    from vidya_shared.llm.providers import GeminiProvider

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(429, json={}))))
    with pytest.raises(ProviderError) as e:
        await GeminiProvider("k", "m", 5, 100).complete("s", [ChatMessage("user", "x")])
    assert e.value.status_code == 429 and "rate limit" in e.value.message


@pytest.fixture
def anyio_backend():
    return "asyncio"
