"""HTTP routes. Handlers stay thin: validate input, call a service, return its result."""
from __future__ import annotations

import re

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.catalogue import catalogue
from vidya_shared.settings import get_settings
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry
from app.schemas import (AssistantRequest, ContentTranslateRequest, ExportRequest, FlashcardRequest, LessonRefineRequest, LessonRequest,
                         QuizRequest, SummarizeTextRequest, TranslateLessonRequest,
                         WorksheetRequest)
from app.services.documents.export import markdown_to_docx
from app.services.documents.extract import extract_document, ocr_capability
from app.services.learning import generators
from vidya_shared.llm import probe_provider, provider_status, usage_stats
from app.services.summarizer.service import summarize
from app.services import translation_client

router = APIRouter(prefix="/api")
VERSION = "2.0.0"


@router.get("/health")
async def health(probe: bool = False):
    s = get_settings()
    ocr_ok, ocr_langs = ocr_capability()
    status = provider_status()
    out = {
        "service": "education",
        "version": VERSION,
        "status": "ok" if status["configured"] else "degraded",
        "ai": status,
        "usage": usage_stats(),
        "translation_service": await translation_client.status(),
        "ocr": {"available": ocr_ok, "languages": list(ocr_langs)},
        "limits": {"max_text_chars": s.max_text_chars, "max_upload_mb": s.max_upload_mb,
                   "max_document_pages": s.max_document_pages, "max_document_chars": s.max_document_chars},
    }
    if probe:
        out["ai_check"] = await probe_provider()
        if not out["ai_check"]["reachable"]:
            out["status"] = "degraded"
    return out


@router.get("/capabilities")
def capabilities():
    """Which education features can run now. Local STEM tools never need an AI key or the Translation service."""
    ai = provider_status()["configured"]
    ocr_ok, _ = ocr_capability()
    return {
        "service": "education",
        "features": {
            "lessons": ai, "worksheets": ai, "quizzes": ai, "flashcards": ai, "assistant": ai, "summarizer": ai,
            "document_extraction": True, "ocr": ocr_ok, "stem_topics": True, "simulations": True,
            "village_science": True, "chemistry_tools": True, "explore3d": True, "explore3d_challenges": True,
            "accounts": True,
            "translated_output": "needs the Translation service (Phase 1)",
        },
    }


@router.get("/languages")
def languages():
    return {"languages": registry.all_languages(), "capability_definitions": registry.capability_definitions(),
            "statuses": list(registry.STATUSES)}


@router.get("/catalogue")
def get_catalogue():
    return catalogue()


# ---------- learning ----------
@router.post("/lessons/generate")
async def lesson_generate(req: LessonRequest):
    return await generators.generate_lesson(req)


@router.post("/lessons/refine")
async def lesson_refine(req: LessonRefineRequest):
    return await generators.refine_lesson(req)


@router.post("/lessons/translate")
async def lesson_translate(req: TranslateLessonRequest):
    return await generators.translate_content("lesson", req.lesson.model_dump(), req.target_language, req.grade,
                                              req.allow_untested)


@router.post("/content/translate")
async def content_translate(req: ContentTranslateRequest):
    return await generators.translate_content(req.kind, req.content, req.target_language, req.grade, req.allow_untested)


@router.post("/worksheets/generate")
async def worksheet_generate(req: WorksheetRequest):
    return await generators.generate_worksheet(req)


@router.post("/quizzes/generate")
async def quiz_generate(req: QuizRequest):
    return await generators.generate_quiz(req)


@router.post("/flashcards/generate")
async def flashcards_generate(req: FlashcardRequest):
    return await generators.generate_flashcards(req)


@router.post("/assistant/chat")
async def assistant_chat(req: AssistantRequest):
    return await generators.assistant_reply(req)


# ---------- summariser ----------
@router.post("/summarize/text")
async def summarize_text(req: SummarizeTextRequest):
    return await summarize(req.text, req.format, req.output_language, req.grade, req.allow_untested)


@router.post("/documents/extract")
async def document_extract(file: UploadFile = File(...)):
    data = await _read_upload(file)
    text, report = await run_in_threadpool(extract_document, data, file.filename or "upload")
    return {"text": text, "extraction": report.to_dict()}


@router.post("/summarize/document")
async def summarize_document(
    file: UploadFile = File(...),
    format: str = Form("short"),
    output_language: str = Form("en"),
    grade: int = Form(8),
    allow_untested: bool = Form(False),
):
    data = await _read_upload(file)
    text, report = await run_in_threadpool(extract_document, data, file.filename or "upload")
    if not text.strip():
        raise AppError("no_text_found", "No readable text could be extracted from this document, so it was not "
                       "summarised. " + " ".join(report.warnings), 422, report.to_dict())
    result = await summarize(text, format, output_language, grade, allow_untested, extraction=report.to_dict())
    result["source_text"] = text
    return result


@router.post("/export/docx")
def export_docx(req: ExportRequest):
    content = markdown_to_docx(req.title, req.markdown)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", req.title)[:60].strip("_") or "vidya_ai"
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{safe}.docx"'})


async def _read_upload(file: UploadFile) -> bytes:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise AppError("file_too_large", f"The file is larger than {get_settings().max_upload_mb} MB.", 413)
    return data
