"""Automated checks run on content before teacher review.

They test what a program can test reliably: structure, answer keys, the script of the text, sentence length for the
grade, numbers that are not in the source, overlap with the source, glossary terms, and (registered by other modules)
3D assets and simulation formulas. They cannot tell whether an explanation is scientifically right, so every report
says so, and passing them never counts as approval.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Callable, Optional

from pydantic import ValidationError

from app.schemas import FlashcardSet, LessonContent, QuizContent, WorksheetContent
from vidya_shared.language_registry import registry
from vidya_shared.text_safety import unsupported_numbers

KINDS = ("lesson", "explanation", "summary", "translation", "worksheet", "quiz", "flashcards", "model3d",
         "simulation")
NOTE = ("Automated checks only. They cannot confirm that the science is correct or that a translation keeps its "
        "meaning. A teacher must review this content; passing these checks is not approval.")

_STRUCTURE = {"lesson": LessonContent, "worksheet": WorksheetContent, "quiz": QuizContent, "flashcards": FlashcardSet}
_SCRIPTS = {
    "Devanagari": (0x0900, 0x097F), "Bengali": (0x0980, 0x09FF), "Bengali-Assamese": (0x0980, 0x09FF),
    "Gurmukhi": (0x0A00, 0x0A7F), "Gujarati": (0x0A80, 0x0AFF), "Odia": (0x0B00, 0x0B7F), "Tamil": (0x0B80, 0x0BFF),
    "Telugu": (0x0C00, 0x0C7F), "Kannada": (0x0C80, 0x0CFF), "Malayalam": (0x0D00, 0x0D7F),
    "Arabic": (0x0600, 0x06FF), "Perso-Arabic": (0x0600, 0x06FF),
}
_WORD = re.compile(r"[a-z]{5,}")
_STOP = {"which", "their", "there", "these", "those", "about", "would", "could", "should", "other", "where", "while",
         "because", "between", "through", "after", "before", "under", "every", "being", "using"}

# Extra checks registered by other modules (3D asset validation, simulation formulas): kind -> fn(body) -> checks
_EXTRA: dict[str, list[Callable[[Any], list[dict]]]] = {}


def register_check(kind: str, fn: Callable[[Any], list[dict]]) -> None:
    _EXTRA.setdefault(kind, [])
    if fn not in _EXTRA[kind]:
        _EXTRA[kind].append(fn)


def check(cid: str, label: str, result: str, detail: str = "") -> dict:
    return {"id": cid, "label": label, "result": result, "detail": detail}


def texts(obj: Any) -> list[str]:
    """Every string inside a JSON value, in order (keys excluded)."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [t for v in obj.values() for t in texts(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in texts(v)]
    return []


def script_share(text: str, lang_code: str) -> Optional[float]:
    lang = registry.get_language(lang_code)
    letters = [c for c in text if c.isalpha()]
    if not lang or not letters:
        return None
    if lang["script"] == "Latin":
        return round(sum(c.isascii() for c in letters) / len(letters), 2)
    rng = _SCRIPTS.get(lang["script"])
    if not rng:
        return None
    return round(sum(rng[0] <= ord(c) <= rng[1] for c in letters) / len(letters), 2)


def _structure(kind: str, body: Any) -> list[dict]:
    model = _STRUCTURE.get(kind)
    if model is None:
        ok = bool(" ".join(texts(body)).strip())
        return [check("structure", "Content is present", "pass" if ok else "fail",
                      "" if ok else "The content is empty.")]
    try:
        model.model_validate(body)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        return [check("structure", "Content has every required part", "fail", f"{where}: {first['msg']}")]
    return [check("structure", "Content has every required part", "pass")]


def _answers(kind: str, body: Any) -> list[dict]:
    problems = []
    if kind == "quiz":
        for i, q in enumerate(body.get("questions", []) if isinstance(body, dict) else [], 1):
            opts = [str(o).strip().lower() for o in q.get("options", [])]
            if len(set(opts)) != len(opts):
                problems.append(f"question {i} repeats an option")
            if not isinstance(q.get("correct_index"), int) or not 0 <= q["correct_index"] < len(opts):
                problems.append(f"question {i} has no valid correct answer")
    elif kind == "worksheet":
        for i, q in enumerate(body.get("questions", []) if isinstance(body, dict) else [], 1):
            if q.get("type") == "mcq" and q.get("options"):
                answer = str(q.get("answer", "")).strip().lower()
                opts = [str(o).strip().lower() for o in q["options"]]
                letters = [chr(97 + n) for n in range(len(opts))]
                if answer not in opts and answer.rstrip(").") not in letters and not any(answer in o for o in opts):
                    problems.append(f"question {i}: the answer is not one of the options")
    else:
        return []
    return [check("answers", "Answer key matches the questions", "warning" if problems else "pass",
                  "; ".join(problems[:6]))]


def _language(language: str, body_text: str) -> list[dict]:
    share = script_share(body_text, language)
    name = registry.language_name(language)
    if share is None:
        return [check("language", f"Text is written in {name}", "not_run", "This script cannot be checked automatically.")]
    if share < 0.6:
        return [check("language", f"Text is written in {name}", "warning",
                      f"Only {int(share * 100)}% of the letters are in the {name} script.")]
    return [check("language", f"Text is written in {name}", "pass")]


def _reading_level(grade: Optional[int], language: str, body_text: str) -> list[dict]:
    if not grade or language in ("ja", "zh"):
        return []
    sentences = [s for s in re.split(r"[.!?।|\n]+", body_text) if len(s.split()) >= 3]
    if len(sentences) < 3:
        return []
    avg = sum(len(s.split()) for s in sentences) / len(sentences)
    limit = 18 if grade <= 5 else 22 if grade <= 8 else 28
    if avg > limit:
        return [check("grade_level", f"Sentence length suits class {grade}", "warning",
                      f"Sentences average {avg:.0f} words; for class {grade} aim for {limit} or fewer.")]
    return [check("grade_level", f"Sentence length suits class {grade}", "pass", f"Average {avg:.0f} words.")]


def _source(source: Optional[str], body_text: str) -> list[dict]:
    if not source or len(source.split()) < 30:
        return []
    out = []
    extra = unsupported_numbers(source, body_text)
    out.append(check("unsupported_numbers", "Numbers match the source material", "warning" if extra else "pass",
                     ("These numbers are not in the source; check them: " + ", ".join(extra)) if extra else ""))
    src_words = [w for w in _WORD.findall(source.lower()) if w not in _STOP]
    body_lower = body_text.lower()
    if src_words and script_share(body_text, "en") and script_share(body_text, "en") > 0.8:
        key = [w for w, _ in Counter(src_words).most_common(15)]
        covered = [w for w in key if w in body_lower]
        share = len(covered) / len(key)
        missing = [w for w in key if w not in body_lower][:6]
        out.append(check("source_alignment", "Covers the main ideas of the source", "pass" if share >= 0.4 else "warning",
                         f"{int(share * 100)}% of the source's key words appear."
                         + (f" Missing: {', '.join(missing)}." if share < 0.4 else "")))
    return out


def _terminology(language: str, subject: Optional[str], body_text: str, source: Optional[str]) -> list[dict]:
    """Glossary terms, when the Translation module is loaded in the same server (it is optional for Education)."""
    if language == "en":
        return []
    try:
        from phase1_translation.app import glossary  # type: ignore
    except ImportError:
        return [check("terminology", "Glossary terms are used", "not_run", "The translation glossary is not loaded.")]
    english = source or ""
    hits = glossary.matches(english, language, (subject or "").lower() or None) if english else []
    if not hits:
        return [check("terminology", "Glossary terms are used", "not_run", "No glossary terms apply to this content.")]
    missed = [f"{e['term']} → {e['targets'][language]}" for e in hits if e["targets"][language] not in body_text]
    return [check("terminology", "Glossary terms are used", "warning" if missed else "pass",
                  ("Expected glossary terms not used: " + "; ".join(missed[:6])) if missed else "")]


def _translation(body: Any, source: Optional[str], language: str, subject: Optional[str]) -> list[dict]:
    translated = body.get("text") if isinstance(body, dict) else None
    if not source or not translated:
        return [check("translation", "Translation keeps numbers, units, formulas and terms", "fail",
                      "A translation item needs the original text and the translated text.")]
    try:
        from phase1_translation.app.validation import check_translation  # type: ignore
    except ImportError:
        return [check("translation", "Translation keeps numbers, units, formulas and terms", "not_run",
                      "The Accuracy Guardian (Translation module) is not loaded.")]
    report = check_translation(source, translated, language, subject=subject)
    worst = "warning" if not report["passed"] else "pass"
    return [check("translation", "Translation keeps numbers, units, formulas and terms", worst,
                  " ".join(i["message"] for i in report["issues"][:5]))]


def run_checks(kind: str, body: Any, *, language: str, grade: Optional[int] = None, subject: Optional[str] = None,
               source_text: Optional[str] = None) -> dict:
    body_text = "\n".join(texts(body))
    results = _structure(kind, body) + _answers(kind, body) + _language(language, body_text)
    results += _reading_level(grade, language, body_text)
    if kind == "translation":
        results += _translation(body, source_text, language, subject)
    else:
        results += _source(source_text, body_text)
        results += _terminology(language, subject, body_text, source_text if language != "en" else None)
    for fn in _EXTRA.get(kind, []):
        try:
            results += fn(body)
        except Exception as exc:  # a broken extra check must not block review
            results.append(check(getattr(fn, "__name__", "extra"), "Additional check", "not_run", str(exc)[:200]))
    results.append(check("meaning", "Scientific correctness and meaning", "not_run",
                         "Only a teacher can confirm this."))
    counts = Counter(r["result"] for r in results)
    return {"checks": results, "summary": {k: counts.get(k, 0) for k in ("pass", "warning", "fail", "not_run")},
            "note": NOTE}
