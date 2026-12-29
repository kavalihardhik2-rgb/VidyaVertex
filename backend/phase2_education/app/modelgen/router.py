"""Model generation API: /api/model-generation/*

Login is required to generate. Generated models are content items (kind "model3d"), so who can open, review,
approve and assign them follows the same rules as all other content (app.permissions): the author and their
reviewing teacher see the current version; students see a model only when it is approved and assigned to their class.
"""
from __future__ import annotations

import json
import time
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import permissions
from app.models3d import challenges
from app.review import store as review_store
from app.routes.accounts import _csrf, current_user, require_user
from app.routes.models3d import ChallengeAnswers, ChallengeRequest, HotspotText, ModelText, QuestionText
from app.services import translation_client
from app.services.documents.extract import extract_document
from app.schemas import AIMeta
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry
from vidya_shared.settings import get_settings

from . import concepts, providers, service
from .geometry import QUALITY
from .templates import TEMPLATES

router = APIRouter(prefix="/api/model-generation", tags=["model generation"])

TRANSLATIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS model_translations(
  item_id INTEGER NOT NULL REFERENCES content_items(id) ON DELETE CASCADE, version INTEGER NOT NULL,
  language TEXT NOT NULL, text_json TEXT NOT NULL, meta_json TEXT NOT NULL, created REAL NOT NULL,
  PRIMARY KEY(item_id, version, language));
"""


@router.get("/capabilities")
def capabilities():
    return {
        "methods": {
            "reuse": {"available": True, "label": "Reuse an existing model",
                      "detail": "The 3D Explore library and models you generated before are checked first."},
            "procedural": {"available": True, "label": "Build from a scientific template",
                           "templates": [{"id": t.id, "subject": t.subject, "examples": service.EXAMPLES[t.id]}
                                         for t in TEMPLATES.values()]},
            "ai_3d": {"available": providers.status()["configured"], "label": "AI text-to-3D generation",
                      **providers.status()},
        },
        "concept_extraction": "ai" if concepts.ai_available() else "keywords",
        "qualities": list(QUALITY),
        "steps": [{"id": s, "label": label} for s, label in service.STEPS],
        "note": "A 2D picture is never shown as a 3D model. If no method fits, nothing is generated.",
    }


@router.post("/jobs")
async def create_job(request: Request, user: dict = Depends(require_user),
                     topic: str = Form(default="", max_length=200),
                     text: str = Form(default="", max_length=60_000),
                     grade: Optional[int] = Form(default=None, ge=1, le=12),
                     subject: Optional[str] = Form(default=None, max_length=60),
                     chapter: Optional[str] = Form(default=None, max_length=120),
                     file: Optional[UploadFile] = File(default=None)):
    _csrf(request)
    file_name = None
    if file is not None and file.filename:
        limit = get_settings().max_upload_mb * 1024 * 1024
        data = await file.read(limit + 1)
        if len(data) > limit:
            raise AppError("file_too_large", f"The file is larger than {get_settings().max_upload_mb} MB.", 413)
        extracted, report = await run_in_threadpool(extract_document, data, file.filename)
        if not extracted.strip():
            raise AppError("no_text_found", "No readable text was found in this file. " + " ".join(report.warnings),
                           422, report.to_dict())
        text, file_name = (text + "\n\n" + extracted).strip(), file.filename[:120]
    if not topic.strip() and not text.strip():
        raise AppError("invalid_input", "Give a topic, a description, textbook text or a PDF.", 422)
    job = service.start_job(user, {"topic": topic.strip(), "text": text, "grade": grade, "subject": subject,
                                   "chapter": chapter, "file_name": file_name})
    return job.public()


@router.get("/jobs/{job_id}")
def job_status(job_id: str, user: dict = Depends(require_user)):
    return service.get_job(job_id, user).public()


# ------------------------------------------------------------------ library and viewing
def _visible(con, user: Optional[dict], item_id: int) -> tuple[dict, dict]:
    """(row, body) the user may see: the current version for the author or their reviewer, otherwise the approved
    version for a student whose class it is assigned to."""
    row = review_store.get_row(con, item_id)
    if not row or row["kind"] != "model3d":
        raise AppError("not_found", "No generated model with that id.", 404)
    if user and (row["owner_id"] == user["id"] or permissions.can_review(con, user, dict(row))):
        return dict(row), json.loads(row["body_json"])
    if user and row["approved_version"] is not None and permissions.assigned_to_my_class(con, user, item_id):
        return dict(row), json.loads(row["approved_body_json"])
    if not user:
        raise AppError("not_logged_in", "Please log in to open this model.", 401)
    raise AppError("forbidden", "You do not have access to this model.", 403)


@router.get("/library")
def library(user: dict = Depends(require_user), scope: Literal["mine", "review", "class"] = "mine",
            q: Optional[str] = Query(default=None, max_length=100), subject: Optional[str] = Query(default=None, max_length=60),
            chapter: Optional[str] = Query(default=None, max_length=120)):
    from app.review.router import list_items
    items = list_items(user=user, scope=scope, status=None, kind="model3d", q=q, limit=100)["items"]
    if subject:
        items = [i for i in items if (i.get("subject") or "").lower() == subject.lower()]
    out = []
    with review_store.connect() as con:
        for i in items:
            row = review_store.get_row(con, i["id"])
            body = json.loads(row["approved_body_json"] if scope == "class" else row["body_json"])
            if chapter and chapter.lower() not in (body.get("chapter") or "").lower():
                continue
            out.append(i | {"chapter": body.get("chapter"), "method": body.get("method"), "summary": body.get("summary")})
    return {"models": out, "scope": scope}


@router.get("/models/{item_id}")
def model_detail(item_id: int, request: Request):
    user = current_user(request)
    with review_store.connect() as con:
        row, body = _visible(con, user, item_id)
    return {"id": f"gen-{item_id}", "item_id": item_id, "title": body["title"], "subject": body.get("subject"),
            "classes": body.get("classes") or [], "summary": body.get("summary", ""), "note": body.get("note"),
            "hotspots": body["hotspots"], "questions": body.get("questions", []), "method": body.get("method"),
            "chapter": body.get("chapter"), "quality": body.get("quality", {}), "status": row["status"],
            "approved": row["approved_version"] is not None, "provenance": body.get("provenance"),
            "file": f"/api/model-generation/models/{item_id}/model.glb?quality=balanced"}


@router.get("/models/{item_id}/model.glb")
def model_file(item_id: int, request: Request, quality: str = Query(default="balanced")):
    if quality not in QUALITY:
        raise AppError("invalid_input", f"Quality must be one of: {', '.join(QUALITY)}.", 422)
    with review_store.connect() as con:
        _visible(con, current_user(request), item_id)
    path = service.glb_path(item_id, quality)
    if not path.is_file():
        path = service.glb_path(item_id, "balanced")  # AI-made models have one quality level
    if not path.is_file():
        raise AppError("not_found", "The 3D file for this model is missing.", 404)
    return FileResponse(path, media_type="model/gltf-binary", headers={"Cache-Control": "private, max-age=3600"})


class TranslateRequest(BaseModel):
    language: str
    grade: int = Field(default=8, ge=1, le=16)
    allow_untested: bool = False


@router.post("/models/{item_id}/translate")
async def translate(item_id: int, req: TranslateRequest, request: Request):
    """Translates only the text. The 3D file is the same in every language, so nothing is regenerated."""
    user = current_user(request)
    with review_store.connect() as con:
        con.executescript(TRANSLATIONS_SCHEMA)
        row, body = _visible(con, user, item_id)
        version = row["version"] if (row["owner_id"] == user["id"] or permissions.can_review(con, user, row)) \
            else row["approved_version"]
        cached = con.execute("SELECT text_json, meta_json FROM model_translations WHERE item_id = ? AND version = ? "
                             "AND language = ?", (item_id, version, req.language)).fetchone()
    if cached:
        return {"language": req.language, "text": json.loads(cached["text_json"]), "meta": json.loads(cached["meta_json"]),
                "cached": True}
    if req.language == "en":
        raise AppError("same_language", "The model text is already in English.", 422)
    status = registry.require(req.language, "text_translation", req.allow_untested)
    source = ModelText(title=body["title"], summary=body.get("summary") or "", note=body.get("note"),
                       hotspots=[HotspotText(id=h["id"], label=h["label"], insight=h["insight"], more=h.get("more"))
                                 for h in body["hotspots"]],
                       questions=[QuestionText(question=x["question"], options=x["options"])
                                  for x in body.get("questions", [])])
    out, tmeta = await translation_client.translate_structured(source.model_dump(), req.language, req.grade, ModelText,
                                                               req.allow_untested)
    if [h.id for h in out.hotspots] != [h.id for h in source.hotspots] or \
            [len(x.options) for x in out.questions] != [len(x.options) for x in source.questions]:
        raise AppError("translation_mismatch", "The translation came back incomplete. Please try again.", 502)
    warnings = ["Translated by AI and not yet reviewed by a fluent speaker."]
    if status == "not_tested":
        warnings.append("This language has not been tested.")
    meta = AIMeta(provider=tmeta["provider"], model=tmeta["model"], language_status={req.language: status},
                  warnings=warnings).model_dump()
    with review_store.connect() as con:
        con.execute("INSERT OR REPLACE INTO model_translations(item_id, version, language, text_json, meta_json, created) "
                    "VALUES(?,?,?,?,?,?)", (item_id, version, req.language, json.dumps(out.model_dump(), ensure_ascii=False),
                                            json.dumps(meta, ensure_ascii=False), time.time()))
    return {"language": req.language, "text": out.model_dump(), "meta": meta, "cached": False}


def _challenge_model(body: dict, item_id: int) -> dict:
    return {"id": f"gen-{item_id}", "title": body["title"], "hotspots": body["hotspots"],
            "questions": body.get("questions", [])}


@router.post("/models/{item_id}/challenges")
def start_challenge(item_id: int, req: ChallengeRequest, request: Request):
    with review_store.connect() as con:
        _, body = _visible(con, current_user(request), item_id)
    return challenges.new_round(_challenge_model(body, item_id), req.mode, req.texts)


@router.post("/models/{item_id}/challenges/check")
def check_challenge(item_id: int, req: ChallengeAnswers, request: Request):
    with review_store.connect() as con:
        _, body = _visible(con, current_user(request), item_id)
    return challenges.check_round(_challenge_model(body, item_id), req.round, req.answers) | {"recorded": False}
