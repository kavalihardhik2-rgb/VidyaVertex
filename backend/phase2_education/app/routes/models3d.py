"""3D Explore routes. A separate router so the rest of the API is unchanged."""
from __future__ import annotations

from typing import Optional

import time

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app import models3d
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry
from app.accounts import store
from app.models3d import challenges, solids
from app.routes.accounts import current_user
from app.schemas import AIMeta
from app.services import translation_client

router = APIRouter(prefix="/api/models3d")


@router.get("")
def list_models():
    return {"models": [models3d.summary(m) for m in models3d.catalogue()],
            "shapes": {k: {"title": v["title"], "params": v["params"], "defaults": v["defaults"]}
                       for k, v in solids.SHAPES.items()},
            "limits": solids.LIMITS}


@router.get("/search")
def search_models(q: str = Query(..., min_length=1, max_length=200)):
    matches = models3d.search(q)
    return {"query": q, "matches": matches,
            "message": None if matches else "There is no 3D model for this topic yet."}


# ---------- shapes lab ----------
def _dims(shape, a, l, b, h, r):
    return solids.validate(shape, {"a": a, "l": l, "b": b, "h": h, "r": r})


@router.get("/solids/{shape}")
def solid_info(shape: str, a: Optional[float] = None, l: Optional[float] = None, b: Optional[float] = None,
               h: Optional[float] = None, r: Optional[float] = None):
    d = _dims(shape, a, l, b, h, r)
    _, hotspots = solids.build(shape, d)
    query = "&".join(f"{k}={v:g}" for k, v in d.items())
    return {"shape": shape, "title": solids.SHAPES[shape]["title"], "dimensions": d,
            "properties": solids.properties(shape, d), "hotspots": hotspots,
            "file": f"/api/models3d/solids/{shape}/model.glb?{query}"}


@router.get("/solids/{shape}/model.glb")
def solid_glb(shape: str, a: Optional[float] = None, l: Optional[float] = None, b: Optional[float] = None,
              h: Optional[float] = None, r: Optional[float] = None):
    d = _dims(shape, a, l, b, h, r)
    data, _ = solids.build(shape, d)
    return Response(data, media_type="model/gltf-binary", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/{model_id}")
def model_detail(model_id: str):
    m = models3d.get_model(model_id)
    if not m:
        raise AppError("not_found", "That 3D model does not exist.", 404)
    return m


# ---------- translation of the short insights ----------
class HotspotText(BaseModel):
    id: str
    label: str
    insight: str
    more: Optional[str] = None


class QuestionText(BaseModel):
    question: str
    options: list[str] = Field(min_length=2, max_length=4)


class ModelText(BaseModel):
    title: str
    summary: str
    note: Optional[str] = None
    hotspots: list[HotspotText]
    questions: list[QuestionText]


class TranslateModelRequest(BaseModel):
    language: str
    grade: int = Field(default=8, ge=1, le=16)
    allow_untested: bool = False


@router.post("/{model_id}/translate")
async def translate_model(model_id: str, req: TranslateModelRequest):
    m = models3d.get_model(model_id)
    if not m:
        raise AppError("not_found", "That 3D model does not exist.", 404)
    if req.language == "en":
        raise AppError("same_language", "The model text is already in English.", 422)
    status = registry.require(req.language, "text_translation", req.allow_untested)
    source = ModelText(
        title=m["title"], summary=m["summary"], note=m.get("note"),
        hotspots=[HotspotText(id=h["id"], label=h["label"], insight=h["insight"], more=h.get("more")) for h in m["hotspots"]],
        questions=[QuestionText(question=x["question"], options=x["options"]) for x in m["questions"]],
    )
    out, tmeta = await translation_client.translate_structured(source.model_dump(), req.language, req.grade, ModelText,
                                                               req.allow_untested)
    # The translation must keep the same structure, or answers and hotspot positions would no longer line up.
    if [h.id for h in out.hotspots] != [h.id for h in source.hotspots] or \
            [len(x.options) for x in out.questions] != [len(x.options) for x in source.questions]:
        raise AppError("translation_mismatch", "The translation came back incomplete. Please try again.", 502)
    warnings = ["Translated by AI and not yet reviewed by a fluent speaker."]
    if status == "not_tested":
        warnings.append("This language has not been tested.")
    return {"language": req.language, "text": out.model_dump(),
            "meta": AIMeta(provider=tmeta["provider"], model=tmeta["model"],
                           language_status={req.language: status}, warnings=warnings).model_dump()}


# ---------- generic challenges (PRD 9.4): discover, match, quiz, built from each model's metadata ----------
class ChallengeRequest(BaseModel):
    mode: str = Field(pattern="^(discover|match|quiz)$")
    # Optional labels/insights in the language the student is reading; they change only what is shown.
    texts: Optional[dict[str, dict[str, str]]] = None


class ChallengeAnswers(BaseModel):
    round: str = Field(min_length=10, max_length=4000)
    answers: list = Field(max_length=50)


@router.post("/{model_id}/challenges")
def start_challenge(model_id: str, req: ChallengeRequest):
    m = models3d.get_model(model_id)
    if not m:
        raise AppError("not_found", "That 3D model does not exist.", 404)
    return challenges.new_round(m, req.mode, req.texts)


@router.post("/{model_id}/challenges/check")
def check_challenge(model_id: str, req: ChallengeAnswers, request: Request):
    m = models3d.get_model(model_id)
    if not m:
        raise AppError("not_found", "That 3D model does not exist.", 404)
    result = challenges.check_round(m, req.round, req.answers)
    # Progress is recorded only here, after the server has checked a complete round, and only for a logged-in user.
    user = current_user(request)
    result["recorded"] = False
    if user and request.headers.get("x-requested-with") == "vidya":
        with store.connect() as con:
            dup = con.execute("SELECT 1 FROM results WHERE user_id = ? AND kind = 'model_challenge' AND topic LIKE ?",
                              (user["id"], f"%#{result['round_id']}")).fetchone()
            if not dup:  # the same round cannot be counted twice
                con.execute("INSERT INTO results(user_id, kind, topic, score, total, created) VALUES(?,?,?,?,?,?)",
                            (user["id"], "model_challenge", f"{m['title']} ({result['mode']}) #{result['round_id']}",
                             result["score"], result["total"], time.time()))
                result["recorded"] = True
    return result
