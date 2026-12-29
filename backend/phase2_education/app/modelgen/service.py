"""Hybrid 3D model generation pipeline (Vidya Vertex 3.0, module 2).

Decision order: A) reuse an existing model (the 3D Explore catalogue, or a model this person already generated);
B) build it procedurally from a template; C) a real AI text-to-3D provider, if one is configured. If none applies,
the job fails honestly and offers similar existing models and a clearly labelled 2D explanation.

Every result is validated (GLB structure, geometry, materials, textures, size, triangles, labels), stored in three
quality levels, and saved as a content item of kind "model3d" that waits for teacher review. Geometry never depends
on language: translations change only the text.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import shutil
import time
from pathlib import Path
from typing import Any, Optional

from app import models3d
from app.review import store as review_store
from app.review.checks import check, register_check
from vidya_shared.errors import AppError

from . import concepts, providers
from .geometry import QUALITY, Builder
from .templates import COMPLEX_HINTS, TEMPLATES, find_template
from .validate import validate_glb, validate_labels

log = logging.getLogger("vidya.modelgen")

STEPS = [
    ("analysing_textbook", "Analysing textbook"),
    ("extracting_concepts", "Extracting concepts"),
    ("checking_library", "Checking existing model library"),
    ("preparing_model", "Preparing model"),
    ("generating_geometry", "Generating 3D geometry"),
    ("validating_asset", "Validating asset"),
    ("optimising_asset", "Optimising asset"),
    ("preparing_explanation", "Preparing explanation"),
    ("waiting_for_review", "Waiting for teacher review"),
]
QUALITIES = list(QUALITY)  # low, balanced, high
JOB_TTL = 3600
MAX_ACTIVE_JOBS_PER_USER = 2
MAX_JOBS_PER_HOUR = 30


def models_dir() -> Path:
    default = Path(__file__).resolve().parents[2] / "data" / "generated_models"
    return Path(os.getenv("MODELGEN_DIR", str(default)))


def glb_path(item_id: int, quality: str) -> Path:
    return models_dir() / str(int(item_id)) / f"{quality}.glb"


# ------------------------------------------------------------------ jobs (in memory; a restart forgets running jobs)
class Job:
    def __init__(self, owner_id: int, request: dict):
        self.id = secrets.token_urlsafe(12)
        self.owner_id = owner_id
        self.request = request
        self.created = time.time()
        self.step = None
        self.done: list[str] = []
        self.skipped: list[str] = []
        self.state = "running"  # running | waiting_for_review | reused | failed
        self.result: Optional[dict] = None
        self.error: Optional[dict] = None
        self.task: Optional[asyncio.Task] = None

    def enter(self, step: str) -> None:
        if self.step and self.step not in self.done and self.step not in self.skipped:
            self.done.append(self.step)
        self.step = step

    def public(self) -> dict:
        steps = []
        for sid, label in STEPS:
            status = ("done" if sid in self.done else "skipped" if sid in self.skipped else
                      ("failed" if self.state == "failed" else "active") if sid == self.step else "pending")
            if sid == "waiting_for_review" and self.state == "waiting_for_review":
                status = "active"
            steps.append({"id": sid, "label": label, "status": status})
        return {"job_id": self.id, "state": self.state, "steps": steps, "result": self.result, "error": self.error,
                "created": self.created}


_jobs: dict[str, Job] = {}


def _sweep() -> None:
    now = time.time()
    for jid in [j for j, job in _jobs.items() if now - job.created > JOB_TTL and job.state != "running"]:
        _jobs.pop(jid, None)


def prune_orphans() -> int:
    """Remove model folders whose content item no longer exists (deleted by its author or with its account).
    Staging folders of running jobs (job-<id>) are left alone."""
    root = models_dir()
    if not root.is_dir():
        return 0
    with review_store.connect() as con:
        alive = {str(r[0]) for r in con.execute("SELECT id FROM content_items WHERE kind = 'model3d'")}
    removed = 0
    for d in root.iterdir():
        if d.is_dir() and d.name.isdigit() and d.name not in alive:
            shutil.rmtree(d, ignore_errors=True)
            removed += 1
    return removed


def start_job(user: dict, request: dict) -> Job:
    _sweep()
    prune_orphans()
    mine = [j for j in _jobs.values() if j.owner_id == user["id"]]
    if sum(j.state == "running" for j in mine) >= MAX_ACTIVE_JOBS_PER_USER:
        raise AppError("too_many_jobs", "You already have models being generated. Wait for them to finish.", 429)
    if sum(time.time() - j.created < 3600 for j in mine) >= MAX_JOBS_PER_HOUR:
        raise AppError("rate_limited", "You have generated many models this hour. Please try again later.", 429)
    job = Job(user["id"], request)
    _jobs[job.id] = job
    job.task = asyncio.create_task(_run(job, user))
    return job


def get_job(job_id: str, user: dict) -> Job:
    job = _jobs.get(job_id)
    if not job or job.owner_id != user["id"]:
        raise AppError("not_found", "No such generation job.", 404)
    return job


# ------------------------------------------------------------------ pipeline
async def _run(job: Job, user: dict) -> None:
    try:
        await _pipeline(job, user)
    except AppError as exc:
        job.state, job.error = "failed", {"code": exc.code, "message": exc.message}
    except Exception:  # never leave a job running forever
        log.exception("Model generation failed")
        job.state, job.error = "failed", {"code": "generation_failed", "message": "Model generation failed. Please retry."}


def _search(text: str) -> list[dict]:
    return models3d.search(text, limit=3) if text.strip() else []


async def _pipeline(job: Job, user: dict) -> None:
    req = job.request
    topic, text = req.get("topic") or "", req.get("text") or ""
    # 1. Analysing textbook
    job.enter("analysing_textbook")
    if not text.strip():
        job.skipped.append("analysing_textbook")
    # 2. Extracting concepts
    job.enter("extracting_concepts")
    found, ai_meta = await concepts.extract(topic, text, req.get("grade"), req.get("subject"))
    # 3. Checking the existing library: the catalogue first, then this person's own generated models
    job.enter("checking_library")
    probe = " ".join([topic, found.main_object]).strip()
    template = find_template(probe) or (find_template(text[:2000]) if text else None)
    matches = _search(found.main_object) or _search(topic)
    best = matches[0] if matches else None
    # A catalogue model is reused when it is a strong match and, if a template also fits, shows the same object
    # (the "cell" in an electric circuit is not the animal cell; a sodium atom is not the carbon atom).
    if best and best["score"] >= 4 and (template is None or _same_object(best, template)):
        return _reused(job, {"method": "reuse", "catalogue_id": best["id"], "title": best["title"],
                             "message": f"The 3D Explore library already has “{best['title']}”, so it was reused "
                                        "instead of making another copy.", "concepts": found.model_dump()})
    own = _own_copy(user, template) if template else None
    if own:
        return _reused(job, {"method": "reuse_generated", "item_id": own["id"], "title": own["title"],
                             "message": "You already generated this model, so it was reopened instead of making a copy.",
                             "concepts": found.model_dump()})
    # 4. Preparing the model: a template (method B), or an AI 3D provider (method C)
    job.enter("preparing_model")
    provider = providers.get_text3d_provider()
    if template is None and provider is None:
        complex_object = any(h in probe.lower() for h in COMPLEX_HINTS)
        job.state = "failed"
        job.error = {
            "code": "no_generation_method",
            "message": (f"“{found.main_object}” needs AI 3D generation, and no AI text-to-3D service is configured. "
                        if complex_object else
                        f"Vidya Vertex cannot build a reliable 3D model of “{found.main_object}” yet. ")
                       + "Nothing was generated.",
            "suggestions": [m | {"reason": "similar existing model"} for m in matches]
                           or [m for m in _search(" ".join(found.keywords))],
            "fallback_2d": _fallback_2d(found),
            "templates": [{"id": t.id, "examples": EXAMPLES[t.id]} for t in TEMPLATES.values()],
        }
        return
    # 5-7. Geometry, validation, optimisation (three quality levels)
    job.enter("generating_geometry")
    staging = models_dir() / f"job-{job.id}"
    staging.mkdir(parents=True, exist_ok=True)
    try:
        if template:
            tid, params = template
            meta = TEMPLATES[tid].meta(params)
            files = await asyncio.to_thread(_build_all, tid, params, staging)
            method, provenance = "procedural", f"Procedural template '{tid}' (built in code from scientific values)"
        else:
            tid, params = None, {}
            data = await provider.generate(f"{found.main_object}: {found.summary}"[:600])
            files = {"balanced": data}
            (staging / "balanced.glb").write_bytes(data)
            meta = _ai_meta(found)
            method, provenance = "ai_3d", f"AI text-to-3D ({provider.name})"
        job.enter("validating_asset")
        reports = {q: validate_glb(files[q], q) for q in files}
        broken = {q: r["errors"] for q, r in reports.items() if not r["ok"]}
        if broken:
            raise AppError("invalid_asset", "The generated 3D file failed validation: "
                           + "; ".join(f"{q}: {', '.join(e)}" for q, e in broken.items()), 502)
        bbox = reports.get("balanced", next(iter(reports.values())))["stats"]["bbox"]
        labels = validate_labels(meta["hotspots"], bbox)
        if not labels["ok"]:
            raise AppError("invalid_labels", "The model's labels are incomplete: " + "; ".join(labels["errors"]), 502)
        job.enter("optimising_asset")
        quality = {q: {"bytes": r["stats"]["bytes"], "triangles": r["stats"]["triangles"],
                       "materials": r["stats"]["materials"]} for q, r in reports.items()}
        # 8. Explanation: checked part texts plus an optional AI guided tour linked to the textbook
        job.enter("preparing_explanation")
        tour, tour_meta = await concepts.guided_tour(meta, text, req.get("grade"))
        for h in meta["hotspots"]:
            if tour.get(h["id"]):
                h["tour"] = tour[h["id"]]
        body = {**meta, "method": method, "template": tid, "params": params, "chapter": req.get("chapter"),
                "requested": {"topic": topic[:200], "source": "pdf" if req.get("file_name") else "text" if text else "topic"},
                "concepts": found.model_dump(), "quality": quality,
                "validation": {"ok": True, "assets": {q: {"ok": r["ok"], "warnings": r["warnings"]} for q, r in reports.items()},
                               "labels": labels, "bbox": bbox},
                "provenance": {"geometry": provenance, "concepts_ai": ai_meta, "tour_ai": tour_meta,
                               "explanations": "Hand-written for the template" if method == "procedural" else "AI-generated"}}
        # 9. Save as content that waits for teacher review
        job.enter("waiting_for_review")
        item = _save_item(user, body, req, source_text=text)
        final = models_dir() / str(item["id"])
        if final.exists():
            shutil.rmtree(final)
        staging.rename(final)
        job.result = {"method": method, "item_id": item["id"], "title": body["title"], "status": item["status"],
                      "quality": quality, "concepts": found.model_dump()}
        job.state = "waiting_for_review"
        job.done += [s for s, _ in STEPS[:-1] if s not in job.done and s not in job.skipped]
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


EXAMPLES = {"molecule": ["carbon dioxide", "ammonia", "methane", "water molecule", "oxygen gas"],
            "atom": ["structure of a sodium atom", "carbon atom", "atomic structure of chlorine"],
            "circuit": ["simple electric circuit", "bulb and cell circuit"],
            "bicycle": ["bicycle brakes and gears", "how a bicycle moves"],
            "neuron": ["structure of a neuron"],
            "heart": ["human heart", "chambers of the heart"]}


def _reused(job: Job, result: dict) -> None:
    """Method A: an existing model answers the request. Nothing new is generated."""
    job.done.append("checking_library")
    job.step = None
    job.skipped += [s for s, _ in STEPS[3:]]
    job.result, job.state = result, "reused"


def _same_object(catalogue_match: dict, template: tuple[str, dict]) -> bool:
    """A catalogue hit counts for atoms/molecules only when it is the same substance (carbon atom ≠ sodium atom)."""
    tid, params = template
    meta = TEMPLATES[tid].meta(params)
    title = catalogue_match["title"].lower()
    return meta["title"].split(" (")[0].lower() in title or title in meta["title"].lower()


def _build_all(tid: str, params: dict, staging: Path) -> dict[str, bytes]:
    out = {}
    for q in QUALITIES:
        b = Builder(q)
        TEMPLATES[tid].build(params, b)
        data = b.export(tid)
        (staging / f"{q}.glb").write_bytes(data)
        out[q] = data
    return out


def _ai_meta(found) -> dict:
    """Labels for an AI-made mesh. Positions cannot be known from the mesh, so the parts are listed without
    positions on the model and the teacher must check them."""
    hs = [{"id": f"part{i + 1}", "label": p.name, "insight": p.role, "more": None, "position": [0.0, 0.0, 0.0],
           "normal": [0.0, 1.0, 0.0]} for i, p in enumerate(found.key_parts[:8])]
    return {"title": found.main_object, "subject": found.subject, "classes": [], "summary": found.summary,
            "note": "AI-generated 3D model. Shape and labels must be checked by a teacher.", "hotspots": hs,
            "questions": [], "keywords": found.keywords}


def _fallback_2d(found) -> Optional[dict]:
    if not found.key_parts:
        return None
    return {"kind": "2d_explanation", "label": "2D explanation — not a 3D model", "title": found.main_object,
            "summary": found.summary, "parts": [p.model_dump() for p in found.key_parts],
            "relationships": found.relationships}


def _own_copy(user: dict, template: tuple[str, dict]) -> Optional[dict]:
    tid, params = template
    with review_store.connect() as con:
        for row in con.execute("SELECT id, title, body_json FROM content_items WHERE owner_id = ? AND kind = 'model3d' "
                               "AND status != 'REJECTED' ORDER BY updated DESC LIMIT 200", (user["id"],)):
            body = json.loads(row["body_json"])
            if body.get("template") == tid and body.get("params") == params:
                return {"id": row["id"], "title": row["title"]}
    return None


def _save_item(user: dict, body: dict, req: dict, source_text: str) -> dict:
    """Store the model as a content item through the review API's own rules (statuses, checks, history)."""
    from app.review.router import ItemCreate, _check_and_queue  # local import: avoids a circular import at startup
    item = ItemCreate(kind="model3d", title=body["title"][:200], language="en", subject=body.get("subject"),
                      grade=req.get("grade"), body=body, source_text=(source_text or None) and source_text[:60000])
    now = time.time()
    with review_store.connect() as con:
        cur = con.execute(
            "INSERT INTO content_items(kind, title, subject, grade, language, owner_id, status, version, body_json, "
            "source_text, created, updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("model3d", item.title, item.subject, item.grade, "en", user["id"], "AI_GENERATED", 1,
             json.dumps(body, ensure_ascii=False), item.source_text, now, now))
        item_id = cur.lastrowid
        review_store.save_version(con, item_id, 1, item.title, body, user["id"])
        review_store.log(con, item_id, 1, user["id"], "created", "AI_GENERATED")
        _check_and_queue(con, item_id, 1, user["id"], kind="model3d", body=body, language="en", grade=item.grade,
                         subject=item.subject, source=item.source_text)
        row = review_store.get_row(con, item_id)
    return {"id": item_id, "status": row["status"]}


# ------------------------------------------------------------------ automated checks for model3d content items
def model_checks(body: Any) -> list[dict]:
    if not isinstance(body, dict):
        return []
    out = []
    v = body.get("validation") or {}
    assets = v.get("assets") or {}
    ok = bool(assets) and all(a.get("ok") for a in assets.values())
    out.append(check("asset", "3D file is valid (structure, geometry, materials, textures, size, triangles)",
                     "pass" if ok else "fail", "" if ok else "The 3D file did not pass validation."))
    labels = validate_labels(body.get("hotspots") or [], v.get("bbox"))
    out.append(check("labels", "Every part has a label and an explanation", "pass" if labels["ok"] else "fail",
                     "; ".join(labels["errors"] + labels["warnings"])))
    ids = {h.get("id") for h in body.get("hotspots") or []}
    bad = [i + 1 for i, q in enumerate(body.get("questions") or [])
           if q.get("hotspot") not in ids or not 0 <= int(q.get("answer", -1)) < len(q.get("options") or [])]
    out.append(check("model_questions", "Quiz questions match the model's parts", "warning" if bad else "pass",
                     f"Check question(s) {', '.join(map(str, bad))}." if bad else ""))
    if body.get("method") == "ai_3d":
        out.append(check("ai_shape", "Shape of the AI-made model", "not_run",
                         "A teacher must check that the AI-made shape is scientifically right."))
    return out


register_check("model3d", model_checks)
