"""Textbook / paragraph summarisation with map-reduce for long inputs."""
from __future__ import annotations

import asyncio

from app.catalogue import learner_description
from vidya_shared.settings import get_settings
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry
from app.schemas import AIMeta
from vidya_shared.chunking import chunk_text
from app.services.learning.prompts import SUMMARY_FORMATS, SUMMARY_RULES, language_instruction
from vidya_shared.llm import generate_text
from vidya_shared.text_safety import UNTRUSTED_RULE, unsupported_numbers, wrap_untrusted

SUMMARIZER_SYSTEM = (
    "You are Vidya Vertex's study-notes writer. You turn educational source text into faithful, student-friendly "
    "study material. Accuracy to the source is more important than style. Copy every number, formula, unit and "
    "definition exactly as the source gives it. Say each point once; merge repeated points. " + UNTRUSTED_RULE
)
MAX_PARALLEL = 3


async def _notes_for_chunk(chunk: str, index: int, total: int, language: str) -> str:
    prompt = (
        f"This is part {index} of {total} of a longer educational text. Write faithful, condensed study notes for "
        "THIS PART ONLY. Keep its section headings as '##' headings, keep every key concept, definition, formula, "
        "number, name and cause-effect relationship. Do not add anything not in the text.\n"
        f"{language_instruction(language)}\n{SUMMARY_RULES}\n\nSource part:\n{wrap_untrusted(chunk)}"
    )
    result = await generate_text(SUMMARIZER_SYSTEM, prompt, max_tokens=2500, temperature=0.2)
    return result.text.strip()


async def summarize(text: str, fmt: str, output_language: str, grade: int, allow_untested: bool,
                    extraction: dict | None = None) -> dict:
    s = get_settings()
    text = (text or "").strip()
    if not text:
        raise AppError("empty_input", "There is no text to summarise.", 422)
    if len(text) < 80:
        raise AppError("input_too_short", "The text is too short to summarise. Paste at least a few sentences.", 422)
    if len(text) > s.max_document_chars:
        raise AppError("input_too_long", f"The text is longer than {s.max_document_chars:,} characters. "
                                         "Summarise it in parts.", 413)
    registry.require(output_language, "ai_generation", allow_untested)
    if fmt not in SUMMARY_FORMATS:
        raise AppError("bad_format", "Unknown summary format.", 422)

    warnings: list[str] = []
    chunks = chunk_text(text, s.summary_chunk_chars)
    source_for_final = text
    stage_note = "the source text"
    if len(chunks) > 1:
        sem = asyncio.Semaphore(MAX_PARALLEL)

        async def run(i, c):
            async with sem:
                return await _notes_for_chunk(c, i + 1, len(chunks), output_language)

        notes = await asyncio.gather(*(run(i, c) for i, c in enumerate(chunks)))
        source_for_final = "\n\n".join(f"<!-- part {i + 1} -->\n{n}" for i, n in enumerate(notes))
        stage_note = (f"condensed notes made from all {len(chunks)} parts of a long source text, in order. Treat "
                      "them as the source")

    prompt = (
        f"Produce {SUMMARY_FORMATS[fmt]}\nReader: {learner_description(grade)} Adjust vocabulary, sentence "
        "complexity, depth, length and technical terms to this reader.\n"
        f"{language_instruction(output_language)}\n{SUMMARY_RULES}\n\n"
        f"Below is {stage_note}:\n{wrap_untrusted(source_for_final)}"
    )
    result = await generate_text(SUMMARIZER_SYSTEM, prompt, max_tokens=4000, temperature=0.2)
    if result.truncated:
        warnings.append("The summary reached the length limit and may end abruptly. Try a shorter format.")
    invented = unsupported_numbers(text, result.text)
    if invented:
        warnings.append("These numbers in the summary were not found in the source: " + ", ".join(invented)
                        + ". Check them against the original.")
    if extraction:
        warnings.extend(extraction.get("warnings", []))
    status = registry.status_of(output_language, "ai_generation")
    if status == "not_tested":
        warnings.append("The output language has not been tested. Ask a fluent speaker to review the summary.")

    return {
        "summary_markdown": result.text.strip(),
        "format": fmt,
        "output_language": output_language,
        "grade": grade,
        "source_stats": {"characters": len(text), "words": len(text.split()), "chunks": len(chunks)},
        "extraction": extraction,
        "meta": AIMeta(provider=result.provider, model=result.model,
                       language_status={output_language: status}, warnings=warnings).model_dump(),
    }
