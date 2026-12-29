"""Prompt templates, kept out of route handlers so they can be reviewed and tuned in one place."""
from __future__ import annotations

from app.catalogue import learner_description
from vidya_shared.language_registry import registry

EDUCATOR_SYSTEM = (
    "You are Vidya Vertex, a careful educational content writer for Indian school classrooms. "
    "You write accurate, age-appropriate material that a teacher will review before use. "
    "Never invent facts, statistics, dates, quotations or sources. If a topic is ambiguous, choose the most "
    "standard school-curriculum interpretation. Do not claim content is curriculum-approved or that a topic "
    "will appear in an exam."
)


def language_instruction(code: str) -> str:
    lang = registry.get_language(code)
    if not lang:
        return f"Write in the language with code '{code}'."
    if code == "en":
        return "Write in clear, simple English (Indian English spelling is fine)."
    return (
        f"Write ALL student-facing text in {lang['name']} ({lang['native_name']}) using the {lang['script']} script. "
        "Keep mathematical notation, chemical formulas, code and units in their standard form. When a technical "
        "term is usually taught with its English name, write the native term and add the English term in brackets "
        "the first time it appears. JSON keys must stay in English."
    )


def learning_context_block(grade: int, subject: str, topic: str, chapter: str | None, difficulty: str,
                           instructions: str | None) -> str:
    lines = [
        f"Learner: {learner_description(grade)}",
        f"Subject: {subject}",
    ]
    if chapter:
        lines.append(f"Chapter: {chapter}")
    lines += [f"Topic: {topic}", f"Difficulty: {difficulty}"]
    if instructions:
        lines.append(f"Teacher's additional instructions (follow them unless they are unsafe or off-topic): {instructions}")
    return "\n".join(lines)


LENGTH_GUIDE = {
    "short": "Keep it brief: 2 sections, 1-2 examples, about 250-400 words of explanation in total.",
    "standard": "3-4 sections, 2-3 examples, about 500-800 words of explanation in total.",
    "detailed": "4-6 sections, 3-4 examples, about 900-1300 words of explanation in total.",
}

SUMMARY_FORMATS = {
    "short": "A SHORT SUMMARY: one heading, then 1-2 short paragraphs (roughly 80-180 words) covering only the most important ideas.",
    "detailed": "A DETAILED SUMMARY: use '##' headings that follow the source's own sections where possible, with a structured explanation of each main idea and its important supporting information.",
    "key_points": "KEY POINTS: organised bullet points grouped under short '##' headings. One idea per bullet. Easy to revise from.",
    "definitions": "IMPORTANT DEFINITIONS: a list of the important terms that the source itself defines or explains, each as '**Term** — student-friendly definition based on the source'. Only include terms present in the source.",
    "revision_notes": "EXAM REVISION NOTES: compact notes with '##' headings, bullets for key facts, a 'Key terms' list, and a 'Relationships / cause-and-effect' list where the source supports it. Do not predict exam questions or say a topic will appear in an exam.",
}

SUMMARY_RULES = (
    "Rules: use ONLY information found in the supplied source text. Do not add outside facts, examples, dates or "
    "numbers. Preserve the original meaning; do not change numbers, names or definitions. Do not drop ideas the "
    "source treats as essential. If the source text is too short or unclear to summarise in the requested format, "
    "say so briefly instead of inventing content. Output Markdown only, with no preamble."
)
