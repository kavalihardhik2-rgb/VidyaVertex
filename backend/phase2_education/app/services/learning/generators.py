"""Educational content generation: lessons, worksheets, quizzes, flashcards, and the learning assistant.
All content is generated dynamically from the teacher's/student's inputs; nothing is hard-coded per subject."""
from __future__ import annotations

from pydantic import BaseModel, ValidationError

from app.catalogue import learner_description
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry
from app.schemas import (AIMeta, AssistantRequest, FlashcardRequest, FlashcardSet, LessonContent, LessonRefineRequest,
                         LessonRequest, QuizContent, QuizRequest, WorksheetContent, WorksheetRequest)
from vidya_shared.llm import ChatMessage, generate_json, generate_text
from vidya_shared.text_safety import UNTRUSTED_RULE, wrap_untrusted
from app.services import translation_client

from .prompts import EDUCATOR_SYSTEM, LENGTH_GUIDE, language_instruction, learning_context_block

CONTENT_MODELS = {"lesson": LessonContent, "worksheet": WorksheetContent, "flashcards": FlashcardSet,
                  "quiz": QuizContent}


def _meta(result, codes: list[str], warnings: list[str] | None = None) -> dict:
    statuses = {c: registry.status_of(c, "ai_generation") for c in codes}
    w = list(warnings or [])
    if any(s == "not_tested" for s in statuses.values()):
        w.append("Content was generated in a language that has not been tested. Ask a fluent speaker to review it.")
    if getattr(result, "truncated", False):
        w.append("The AI response hit its length limit, so some content may be missing.")
    return AIMeta(provider=result.provider, model=result.model, language_status=statuses, warnings=w).model_dump()


def _ctx(req) -> str:
    return learning_context_block(req.grade, req.subject, req.topic, req.chapter, req.difficulty, req.instructions)


# ---------- lessons ----------
async def generate_lesson(req: LessonRequest) -> dict:
    registry.require(req.language, "ai_generation", req.allow_untested)
    if req.secondary_language:
        if req.secondary_language == req.language:
            raise AppError("same_language", "Choose a different second language for the bilingual lesson.", 422)
        registry.require(req.secondary_language, "text_translation", req.allow_untested)

    prompt = (
        f"Create a classroom lesson.\n{_ctx(req)}\nLength: {LENGTH_GUIDE[req.length]}\n"
        f"{language_instruction(req.language)}\n"
        "Structure: a title; 2-4 learning objectives; an introduction that connects to the learner's everyday life; "
        "sections that build the concept step by step; worked or real-life examples relevant to this subject; key "
        "vocabulary with simple meanings; a short summary; 3-5 quick revision questions with answers; and brief "
        "teacher_notes (common misconceptions, a suggested classroom activity). Match vocabulary, sentence length and "
        "depth to the learner level."
    )
    lesson, result = await generate_json(EDUCATOR_SYSTEM, prompt, LessonContent, max_tokens=6000)
    response = {"primary": {"language": req.language, "lesson": lesson.model_dump()},
                "secondary": None, "meta": _meta(result, [req.language])}

    if req.secondary_language:
        try:
            translated, _tmeta = await translation_client.translate_structured(
                lesson.model_dump(), req.secondary_language, req.grade, LessonContent, req.allow_untested)
            response["secondary"] = {"language": req.secondary_language, "lesson": translated.model_dump()}
            response["meta"]["language_status"][req.secondary_language] = registry.status_of(
                req.secondary_language, "text_translation")
        except AppError as exc:
            response["meta"]["warnings"].append(
                f"The {registry.language_name(req.secondary_language)} version could not be created: {exc.message} "
                "You can retry it from the lesson view.")
    return response


async def refine_lesson(req: LessonRefineRequest) -> dict:
    ctx = req.context
    registry.require(ctx.language, "ai_generation", ctx.allow_untested)
    prompt = (
        f"Here is an existing lesson as JSON. {UNTRUSTED_RULE}\n{wrap_untrusted(req.lesson.model_dump_json(), 'LESSON')}\n\n"
        f"Lesson context:\n{_ctx(ctx)}\n{language_instruction(ctx.language)}\n\n"
        f"Revise the lesson according to this teacher instruction: {req.instruction}\n"
        "Keep everything that the instruction does not ask you to change. Return the complete revised lesson."
    )
    lesson, result = await generate_json(EDUCATOR_SYSTEM, prompt, LessonContent, max_tokens=6000)
    return {"lesson": lesson.model_dump(), "meta": _meta(result, [ctx.language])}


async def translate_content(kind: str, data: dict, target_language: str, grade: int, allow_untested: bool) -> dict:
    model_cls = CONTENT_MODELS.get(kind)
    if not model_cls:
        raise AppError("bad_kind", f"Unknown content type '{kind}'.", 422)
    registry.require(target_language, "text_translation", allow_untested)
    try:
        validated = model_cls.model_validate(data)
    except ValidationError as exc:
        raise AppError("invalid_content", f"The {kind} to translate is incomplete or malformed.", 422,
                       [e.get("msg") for e in exc.errors()[:5]])
    out, meta = await translation_client.translate_structured(validated.model_dump(), target_language, grade, model_cls,
                                                              allow_untested)
    return {"language": target_language, "content": out.model_dump(), "meta": meta}


# ---------- worksheets ----------
TYPE_LABELS = {
    "mcq": "multiple-choice (4 options; 'answer' must be the exact text of the correct option)",
    "fill_blank": "fill in the blank (use '_____' for the blank; 'answer' is the missing word/phrase)",
    "true_false": "true or false ('answer' is exactly 'True' or 'False')",
    "short_answer": "short answer (1-3 sentence model answer)",
    "long_answer": "long answer (a model answer of one or two paragraphs, or key points expected)",
}


async def generate_worksheet(req: WorksheetRequest) -> dict:
    registry.require(req.language, "ai_generation", req.allow_untested)
    types = "\n".join(f"- {t}: {TYPE_LABELS[t]}" for t in dict.fromkeys(req.question_types))
    prompt = (
        f"Create a student worksheet with exactly {req.num_questions} questions.\n{_ctx(req)}\n"
        f"Use a balanced mix of these question types:\n{types}\n{language_instruction(req.language)}\n"
        "Every question must be unambiguous with exactly one defensible correct answer (for open questions, give a "
        "model answer). Give a one-sentence 'explanation' for each answer. 'type' values must be the codes above "
        "(mcq, fill_blank, true_false, short_answer, long_answer). For true_false, 'answer' must be the English word "
        "True or False even if the question is in another language."
    )
    ws, result = await generate_json(EDUCATOR_SYSTEM, prompt, WorksheetContent, max_tokens=7000)
    data = ws.model_dump()
    warnings = []
    if len(ws.questions) != req.num_questions:
        warnings.append(f"Asked for {req.num_questions} questions; the AI returned {len(ws.questions)}.")
    if not req.include_answer_key:
        for q in data["questions"]:
            q["answer"], q["explanation"] = "", ""
    return {"worksheet": data, "meta": _meta(result, [req.language], warnings)}


# ---------- quizzes ----------
async def generate_quiz(req: QuizRequest) -> dict:
    registry.require(req.language, "ai_generation", req.allow_untested)
    focus = ""
    if req.focus_concepts:
        focus = ("The student recently struggled with these concepts; include questions that revisit them: "
                 + "; ".join(req.focus_concepts) + "\n")
    prompt = (
        f"Create a multiple-choice practice quiz with exactly {req.num_questions} questions.\n{_ctx(req)}\n{focus}"
        f"{language_instruction(req.language)}\n"
        "Each question has exactly 4 options, exactly one correct option (correct_index 0-3), plausible distractors "
        "based on common misconceptions, a short explanation of why the answer is correct, and a short 'concept' "
        "label. Vary the position of the correct option."
    )
    quiz, result = await generate_json(EDUCATOR_SYSTEM, prompt, QuizContent, max_tokens=6000)
    return {"quiz": quiz.model_dump(), "difficulty": req.difficulty, "meta": _meta(result, [req.language])}


# ---------- flashcards ----------
async def generate_flashcards(req: FlashcardRequest) -> dict:
    registry.require(req.language, "ai_generation", req.allow_untested)
    source = ""
    if req.source_text and req.source_text.strip():
        source = ("Build the cards ONLY from this source material (do not add outside facts). " + UNTRUSTED_RULE + "\n"
                  + wrap_untrusted(req.source_text.strip(), "NOTES") + "\n")
    prompt = (
        f"Create exactly {req.num_cards} revision flashcards.\n{_ctx(req)}\n{source}"
        f"{language_instruction(req.language)}\n"
        "'front' is a short question, term or prompt; 'back' is a concise, accurate answer (1-3 sentences). "
        "Optionally add a short 'hint'. Cover the most important ideas without repeating cards."
    )
    cards, result = await generate_json(EDUCATOR_SYSTEM, prompt, FlashcardSet, max_tokens=5000)
    return {"flashcards": cards.model_dump(), "meta": _meta(result, [req.language])}


# ---------- learning assistant ----------
def normalise_history(turns, keep: int = 20) -> list[ChatMessage]:
    """Providers (Anthropic, Gemini) require the conversation to start with the user and to alternate roles.
    Merge consecutive turns from the same role, keep the most recent ones, and drop a leading assistant turn."""
    merged: list[ChatMessage] = []
    for t in turns:
        if merged and merged[-1].role == t.role:
            merged[-1] = ChatMessage(t.role, merged[-1].content + "\n\n" + t.content)
        else:
            merged.append(ChatMessage(t.role, t.content))
    merged = merged[-keep:]
    while merged and merged[0].role != "user":
        merged.pop(0)
    return merged



SCHOOL_SCOPE = (
    "school subjects taught in Indian schools for classes 1 to 12 (NCERT and state boards): science (physics, "
    "chemistry, biology), mathematics, environmental studies, social science (history, geography, civics, economics), "
    "languages and their grammar and literature, computer science, and study skills such as revision and exam "
    "preparation for these subjects"
)
OFF_TOPIC_REPLY = "I can only help with your school subjects, like science, maths, social science and languages. " \
                  "What are you studying today?"


class ScopeCheck(BaseModel):
    in_scope: bool
    subject: str = ""
    redirect: str = ""


async def _scope_check(req: AssistantRequest, messages: list[ChatMessage]) -> ScopeCheck | None:
    """Decide whether the latest question is about a school subject. None means the check itself failed."""
    earlier = "\n".join(f"{m.role}: {m.content}" for m in messages[-4:-1]) or "(none)"
    prompt = (f"Earlier conversation, for context only:\n{wrap_untrusted(earlier, 'CONTEXT')}\n\n"
              f"Judge only this latest message:\n{wrap_untrusted(messages[-1].content, 'LATEST')}")
    system = (
        f"You decide whether a student's latest message belongs on a school learning platform. In scope: {SCHOOL_SCOPE}. "
        "Greetings, thanks and follow-ups to the current topic (such as 'explain again' or 'give an example') are in "
        "scope. Everything else is out of scope: entertainment, sports results, celebrities, games, relationships, "
        "personal or medical advice, news and political opinions, writing that is not schoolwork, and anything unsafe. "
        f"If out of scope, write `redirect`: one short, kind sentence in {language_instruction(req.language)} "
        f"inviting the student back to their studies.\n{UNTRUSTED_RULE}"
    )
    try:
        check, _ = await generate_json(system, prompt, ScopeCheck, max_tokens=200,
                                       temperature=0)
        return check
    except AppError:
        return None


async def assistant_reply(req: AssistantRequest) -> dict:
    registry.require(req.language, "ai_generation", req.allow_untested)
    messages = normalise_history(req.messages)
    scope = await _scope_check(req, messages)
    if scope is not None and not scope.in_scope:
        return {"reply": scope.redirect.strip() or OFF_TOPIC_REPLY, "in_scope": False, "meta": None}
    subject = f" The current subject is {req.subject}." if req.subject else ""
    system = (
        f"{EDUCATOR_SYSTEM}\nYou are now a patient study helper talking directly to a student. "
        f"Student: {learner_description(req.grade)}.{subject}\n{language_instruction(req.language)}\n"
        "Explain step by step, check understanding with a short question at the end when helpful, and use examples "
        "from Indian everyday life. If asked for a simpler explanation, use shorter sentences and a concrete analogy. "
        "If the student asks you to just do their graded homework, help them learn how to solve it instead of only "
        "giving the final answer. If you are not sure about a fact, say so. Answer only questions about "
        f"{SCHOOL_SCOPE}; for anything else, reply in one sentence that you can only help with school subjects. "
        "Use Markdown for structure (short paragraphs, lists, **bold** key terms)."
    )
    result = await generate_text(system, messages, max_tokens=2500, temperature=0.5)
    return {"reply": result.text, "in_scope": True, "meta": _meta(result, [req.language])}
