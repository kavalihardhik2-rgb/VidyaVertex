"""TEST-ONLY stub of an OpenAI-compatible /v1/chat/completions endpoint, used for end-to-end UI tests when no
real API key is available. It lets us exercise the real HTTP adapter, the backend and the frontend together.
Its replies are clearly-labelled placeholders ("[STUB]"), not educational content, and it is never used by the
application itself.

Run:  python tests/e2e/stub_llm_server.py   (listens on 127.0.0.1:9100)
Then: LLM_PROVIDER=openai_compatible OPENAI_BASE_URL=http://127.0.0.1:9100/v1 OPENAI_MODEL=stub uvicorn app.main:app
"""
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


def _block(user: str, label: str):
    """Text between the app's 'BEGIN <label> <tag>' and 'END <label> <tag>' markers."""
    m = re.search(rf"BEGIN {label} (\w+)\n(.*)\nEND {label} \1", user, re.S)
    return m.group(2) if m else ""


def _tag_strings(obj, tag):
    """Test double for structured translation: prefix every string except ids, types and True/False answers."""
    if isinstance(obj, dict):
        return {k: (v if k in ("id", "type") else _tag_strings(v, tag)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_tag_strings(v, tag) for v in obj]
    if isinstance(obj, str) and obj not in ("True", "False"):
        return tag + obj
    return obj


def reply_for(system: str, user: str) -> str:
    if "Translate every human-readable string value" in user and '"title":' not in system:
        # Phase 1 generic structured translation (no schema in the system prompt).
        obj = json.loads(_block(user, "JSON"))
        if "hotspots" in obj:
            return json.dumps(_tag_strings(obj, "[STUB-KN] "), ensure_ascii=False)
        if "learning_objectives" in obj:
            obj["title"] = "[STUB translated] " + obj["title"]
            return json.dumps(obj, ensure_ascii=False)
        return json.dumps(_tag_strings(obj, "[STUB translated] "), ensure_ascii=False)
    if system.startswith("You identify languages."):
        return "hi"
    if system.startswith("Reply with the single word OK."):
        return "OK"
    if '"title": "TranslationOut"' in system:
        src = _block(user, "TEXT")
        return json.dumps({"translated_text": f"[STUB translation] {src}", "detected_language": "en",
                           "pronunciation": "[stub romanisation]" if "pronunciation" in user else None, "notes": None})
    if '"title": "LessonContent"' in system:
        if "Translate every" in user:
            original = json.loads(_block(user, "JSON"))
            original["title"] = "[STUB translated] " + original["title"]
            return json.dumps(original, ensure_ascii=False)
        topic = re.search(r"Topic: (.*)", user)
        title = f"[STUB] Lesson: {topic.group(1) if topic else 'topic'}"
        return json.dumps({"title": title, "learning_objectives": ["[stub objective 1]", "[stub objective 2]"],
                           "introduction": "[stub introduction]",
                           "sections": [{"heading": "[stub section]", "explanation": "[stub explanation]"}],
                           "examples": [{"title": "[stub example]", "explanation": "[stub example text]"}],
                           "key_vocabulary": [{"term": "[term]", "meaning": "[meaning]"}],
                           "summary": "[stub summary]",
                           "revision_questions": [{"question": "[stub question]", "answer": "[stub answer]"}],
                           "teacher_notes": "[stub teacher notes]"}, ensure_ascii=False)
    if '"title": "ModelText"' in system:
        obj = json.loads(_block(user, "JSON"))
        tag = "[STUB-KN] "
        obj["title"] = tag + obj["title"]
        for h in obj["hotspots"]:
            h["label"], h["insight"] = tag + h["label"], tag + h["insight"]
        for x in obj["questions"]:
            x["question"] = tag + x["question"]
            x["options"] = [tag + o for o in x["options"]]
        return json.dumps(obj, ensure_ascii=False)
    if '"title": "ScopeCheck"' in system:
        return json.dumps({"in_scope": "cricket" not in _block(user, "LATEST").lower(), "subject": "",
                           "redirect": "[STUB] I can only help with your school subjects."})
    if '"title": "WorksheetContent"' in system:
        return json.dumps({"title": "[STUB] Worksheet", "instructions": "[stub instructions]", "questions": [
            {"type": "mcq", "question": "[stub MCQ]", "options": ["A1", "B1", "C1", "D1"], "answer": "B1", "explanation": "[why B1]"},
            {"type": "fill_blank", "question": "[stub] The _____ is here.", "answer": "blank", "explanation": "[why]"},
            {"type": "true_false", "question": "[stub true/false]", "answer": "True", "explanation": "[why]"},
            {"type": "short_answer", "question": "[stub short]", "answer": "[model answer]", "explanation": ""}]})
    if '"title": "QuizContent"' in system:
        return json.dumps({"title": "[STUB] Quiz", "questions": [
            {"question": f"[stub Q{i}]", "options": ["opt0", "opt1", "opt2", "opt3"], "correct_index": i % 4,
             "explanation": f"[stub explanation {i}]", "concept": f"concept-{i}"} for i in range(3)]})
    if '"title": "FlashcardSet"' in system:
        return json.dumps({"title": "[STUB] Flashcards", "cards": [
            {"front": f"[stub front {i}]", "back": f"[stub back {i}]"} for i in range(3)]})
    if "study-notes writer" in system:
        src = _block(user, "SOURCE")
        first = src.strip().split("\n")[0][:120]
        return f"## [STUB summary]\n- Source began with: {first}"
    return "[STUB assistant reply] I received your question."


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
        msgs = body.get("messages", [])
        system = next((m["content"] for m in msgs if m["role"] == "system"), "")
        user = next((m["content"] for m in reversed(msgs) if m["role"] == "user"), "")
        out = json.dumps({"model": "stub-model", "choices": [
            {"message": {"role": "assistant", "content": reply_for(system, user)}, "finish_reason": "stop"}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 9100), Handler).serve_forever()
