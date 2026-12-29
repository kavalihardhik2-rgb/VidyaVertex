"""Content verification API: /api/content-review/*

Every AI-generated item starts unapproved and moves through
AI_GENERATED -> AUTOMATED_CHECKS_COMPLETED -> PENDING_TEACHER_REVIEW -> TEACHER_APPROVED | NEEDS_CORRECTION | REJECTED.
Only a teacher allowed to review the item (app.permissions) can approve it. Students see someone else's item only
once it is approved and assigned to their class, and then only its approved version. Changing the content of an
approved item sends it back for review; students keep seeing the last approved version meanwhile.
"""
from __future__ import annotations

import json
import time
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, field_validator

from app import permissions
from app.review import store
from app.review.checks import KINDS, run_checks
from app.routes.accounts import _csrf, require_teacher, require_user
from vidya_shared.errors import AppError
from vidya_shared.language_registry import registry

router = APIRouter(prefix="/api/content-review", tags=["content review"])

AI_GENERATED = "AI_GENERATED"
CHECKED = "AUTOMATED_CHECKS_COMPLETED"
PENDING = "PENDING_TEACHER_REVIEW"
APPROVED = "TEACHER_APPROVED"
NEEDS_CORRECTION = "NEEDS_CORRECTION"
REJECTED = "REJECTED"
WORKFLOW = [
    {"status": AI_GENERATED, "label": "AI-generated", "meaning": "Made by AI. Not checked and not approved."},
    {"status": CHECKED, "label": "Automated checks done",
     "meaning": "A program checked structure, language and numbers. This is not approval."},
    {"status": PENDING, "label": "Waiting for teacher review", "meaning": "A teacher has not reviewed it yet."},
    {"status": APPROVED, "label": "Teacher-approved", "meaning": "A teacher reviewed and approved this version."},
    {"status": NEEDS_CORRECTION, "label": "Needs correction", "meaning": "A teacher asked for changes."},
    {"status": REJECTED, "label": "Rejected", "meaning": "A teacher rejected it. It is not shown to students."},
]

MAX_BODY_BYTES = 300_000
MAX_SOURCE_CHARS = 60_000
MAX_ITEMS_PER_USER = 500


def _language(v: str) -> str:
    v = (v or "").strip().lower()
    if not registry.get_language(v):
        raise ValueError("Unknown language code.")
    return v


def _body_size(body: Any) -> Any:
    if len(json.dumps(body, ensure_ascii=False).encode()) > MAX_BODY_BYTES:
        raise ValueError(f"Content is larger than {MAX_BODY_BYTES // 1000} KB.")
    return body


class ItemCreate(BaseModel):
    kind: Literal[KINDS]  # type: ignore[valid-type]
    title: str = Field(min_length=1, max_length=200)
    language: str
    subject: Optional[str] = Field(default=None, max_length=120)
    grade: Optional[int] = Field(default=None, ge=1, le=16)
    body: Any
    source_text: Optional[str] = Field(default=None, max_length=MAX_SOURCE_CHARS)

    @field_validator("language")
    @classmethod
    def _lang(cls, v: str) -> str:
        return _language(v)

    @field_validator("body")
    @classmethod
    def _size(cls, v: Any) -> Any:
        return _body_size(v)


class ItemEdit(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    body: Any = None
    comment: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("body")
    @classmethod
    def _size(cls, v: Any) -> Any:
        return _body_size(v) if v is not None else v


class ReviewAction(BaseModel):
    action: Literal["approve", "reject", "request_correction", "comment"]
    comment: Optional[str] = Field(default=None, max_length=2000)


class AssignRequest(BaseModel):
    class_id: int = Field(ge=1)


# ------------------------------------------------------------------ helpers
def _load(con, item_id: int) -> dict:
    row = store.get_row(con, item_id)
    if not row:
        raise AppError("not_found", "No content with that id.", 404)
    return row


def _names(con, ids) -> dict[int, str]:
    ids = sorted({i for i in ids if i})
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {r["id"]: r["name"] for r in con.execute(f"SELECT id, name FROM users WHERE id IN ({marks})", ids)}


def _rights(con, user: dict, row) -> dict:
    item = dict(row)
    owner = item["owner_id"] == user["id"]
    reviewer = permissions.can_review(con, user, item)
    return {"can_edit": owner or reviewer, "can_review": reviewer, "can_assign": reviewer and item["approved_version"] is not None,
            "can_delete": owner}


def _check_and_queue(con, item_id: int, version: int, actor: Optional[int], *, kind, body, language, grade, subject,
                     source) -> dict:
    """Run automated checks and move the item to teacher review, logging each status."""
    report = run_checks(kind, body, language=language, grade=grade, subject=subject, source_text=source)
    con.execute("UPDATE content_items SET checks_json = ?, status = ?, updated = ? WHERE id = ?",
                (json.dumps(report, ensure_ascii=False), CHECKED, time.time(), item_id))
    store.log(con, item_id, version, None, "automated_checks", CHECKED, changes=report["summary"])
    con.execute("UPDATE content_items SET status = ? WHERE id = ?", (PENDING, item_id))
    store.log(con, item_id, version, actor, "submitted", PENDING)
    return report


# ------------------------------------------------------------------ routes
@router.get("/workflow")
def workflow():
    return {"statuses": WORKFLOW, "kinds": list(KINDS),
            "note": "Automated checks are never treated as teacher approval."}


@router.post("/items")
def create_item(req: ItemCreate, request: Request, user: dict = Depends(require_user)):
    _csrf(request)
    now = time.time()
    with store.connect() as con:
        if con.execute("SELECT COUNT(*) FROM content_items WHERE owner_id = ?", (user["id"],)).fetchone()[0] >= MAX_ITEMS_PER_USER:
            raise AppError("limit", f"You can keep up to {MAX_ITEMS_PER_USER} items. Delete some first.", 422)
        cur = con.execute(
            "INSERT INTO content_items(kind, title, subject, grade, language, owner_id, status, version, body_json, "
            "source_text, created, updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (req.kind, req.title.strip(), req.subject, req.grade, req.language, user["id"], AI_GENERATED, 1,
             json.dumps(req.body, ensure_ascii=False), req.source_text, now, now))
        item_id = cur.lastrowid
        store.save_version(con, item_id, 1, req.title.strip(), req.body, user["id"])
        store.log(con, item_id, 1, user["id"], "created", AI_GENERATED)
        _check_and_queue(con, item_id, 1, user["id"], kind=req.kind, body=req.body, language=req.language,
                         grade=req.grade, subject=req.subject, source=req.source_text)
        row = store.get_row(con, item_id)
        return store.row_to_item(row) | _rights(con, user, row)


@router.get("/items")
def list_items(user: dict = Depends(require_user),
               scope: Literal["mine", "review", "class"] = "mine",
               status: Optional[str] = Query(default=None, max_length=40),
               kind: Optional[str] = Query(default=None, max_length=20),
               q: Optional[str] = Query(default=None, max_length=100),
               limit: int = Query(default=50, ge=1, le=100)):
    where, args = [], []
    with store.connect() as con:
        if scope == "mine":
            where.append("i.owner_id = ?"); args.append(user["id"])
        elif scope == "review":
            if not permissions.is_teacher(user):
                raise AppError("forbidden", "Only teachers have a review queue.", 403)
            where.append("(i.owner_id = ? OR i.owner_id IN (SELECT m.student_id FROM memberships m JOIN classes c "
                         "ON c.id = m.class_id WHERE c.teacher_id = ?))")
            args += [user["id"], user["id"]]
        else:  # class: approved items assigned to the student's class
            class_id = permissions.student_class_id(con, user) if not permissions.is_teacher(user) else None
            if class_id is None:
                return {"items": [], "scope": scope}
            where.append("i.approved_version IS NOT NULL AND i.id IN (SELECT item_id FROM content_assignments WHERE class_id = ?)")
            args.append(class_id)
        if status and scope != "class":
            where.append("i.status = ?"); args.append(status)
        if kind:
            where.append("i.kind = ?"); args.append(kind)
        if q:
            where.append("LOWER(i.title) LIKE ?"); args.append(f"%{q.lower()}%")
        rows = con.execute(f"SELECT i.* FROM content_items i WHERE {' AND '.join(where)} ORDER BY i.updated DESC LIMIT ?",
                           args + [limit]).fetchall()
        names = _names(con, [r["owner_id"] for r in rows])
    if scope == "class":
        items = [{k: v for k, v in store.approved_view(r).items() if k != "body"} for r in rows]
    else:
        items = [store.row_to_item(r, full=False) | {"owner_name": names.get(r["owner_id"], "")} for r in rows]
    return {"items": items, "scope": scope}


@router.get("/items/{item_id}")
def get_item(item_id: int, user: dict = Depends(require_user)):
    with store.connect() as con:
        row = _load(con, item_id)
        rights = _rights(con, user, row)
        if row["owner_id"] == user["id"] or rights["can_review"]:
            item = store.row_to_item(row) | rights
            item["owner_name"] = _names(con, [row["owner_id"]]).get(row["owner_id"], "")
            if rights["can_review"]:
                item["assigned_classes"] = [dict(r) for r in con.execute(
                    "SELECT c.id, c.name FROM content_assignments a JOIN classes c ON c.id = a.class_id "
                    "WHERE a.item_id = ? AND c.teacher_id = ?", (item_id, user["id"]))]
            return item
        if row["approved_version"] is not None and permissions.assigned_to_my_class(con, user, item_id):
            return store.approved_view(row)
    raise AppError("forbidden", "You do not have access to this content.", 403)


@router.put("/items/{item_id}")
def edit_item(item_id: int, req: ItemEdit, request: Request, user: dict = Depends(require_user)):
    _csrf(request)
    if req.title is None and req.body is None:
        raise AppError("invalid_input", "Send a new title or new content.", 422)
    with store.connect() as con:
        row = _load(con, item_id)
        if not _rights(con, user, row)["can_edit"]:
            raise AppError("forbidden", "You cannot edit this content.", 403)
        title = (req.title or row["title"]).strip()
        old_body = json.loads(row["body_json"])
        body_changed = req.body is not None and req.body != old_body
        now = time.time()
        if not body_changed:
            # A new title does not change what is taught, so the approval stands.
            con.execute("UPDATE content_items SET title = ?, approved_title = CASE WHEN approved_version IS NULL "
                        "THEN approved_title ELSE ? END, updated = ? WHERE id = ?", (title, title, now, item_id))
            store.log(con, item_id, row["version"], user["id"], "renamed", row["status"], req.comment,
                      {"title": [row["title"], title]})
        else:
            version = row["version"] + 1
            changed = sorted(k for k in set(old_body) | set(req.body)
                             if old_body.get(k) != req.body.get(k)) if isinstance(old_body, dict) and isinstance(req.body, dict) else ["content"]
            con.execute("UPDATE content_items SET title = ?, body_json = ?, version = ?, status = ?, updated = ? WHERE id = ?",
                        (title, json.dumps(req.body, ensure_ascii=False), version, AI_GENERATED, now, item_id))
            store.save_version(con, item_id, version, title, req.body, user["id"])
            store.log(con, item_id, version, user["id"], "edited", AI_GENERATED, req.comment, {"changed": changed})
            _check_and_queue(con, item_id, version, user["id"], kind=row["kind"], body=req.body, language=row["language"],
                             grade=row["grade"], subject=row["subject"], source=row["source_text"])
        row = store.get_row(con, item_id)
        return store.row_to_item(row) | _rights(con, user, row)


@router.post("/items/{item_id}/review")
def review_item(item_id: int, req: ReviewAction, request: Request, user: dict = Depends(require_teacher)):
    _csrf(request)
    with store.connect() as con:
        row = _load(con, item_id)
        permissions.require_reviewer(con, user, dict(row))
        status, version, now = row["status"], row["version"], time.time()
        comment = (req.comment or "").strip() or None
        if req.action in ("request_correction", "comment", "reject") and not comment:
            raise AppError("invalid_input", "Add a comment so the author knows what to change.", 422)
        if req.action == "comment":
            store.log(con, item_id, version, user["id"], "comment", status, comment)
        elif req.action == "approve":
            if status not in (PENDING, NEEDS_CORRECTION):
                raise AppError("invalid_state", f"Only content waiting for review can be approved (now: {status}).", 409)
            checks = json.loads(row["checks_json"] or "{}").get("checks", [])
            failed = [c["label"] for c in checks if c["result"] == "fail"]
            if failed:
                raise AppError("checks_failed", "Fix the failing checks before approving: " + "; ".join(failed), 409)
            con.execute("UPDATE content_items SET status = ?, approved_version = ?, approved_title = ?, "
                        "approved_body_json = body_json, updated = ? WHERE id = ?", (APPROVED, version, row["title"], now, item_id))
            store.log(con, item_id, version, user["id"], "approved", APPROVED, comment)
        elif req.action == "request_correction":
            if status == APPROVED:
                raise AppError("invalid_state", "This version is approved. Edit it, or reject it to withdraw it.", 409)
            con.execute("UPDATE content_items SET status = ?, updated = ? WHERE id = ?", (NEEDS_CORRECTION, now, item_id))
            store.log(con, item_id, version, user["id"], "correction_requested", NEEDS_CORRECTION, comment)
        else:  # reject
            # Rejecting an approved item withdraws it from students. Rejecting a newer draft keeps the last approved one.
            if status == APPROVED:
                con.execute("UPDATE content_items SET status = ?, approved_version = NULL, approved_title = NULL, "
                            "approved_body_json = NULL, updated = ? WHERE id = ?", (REJECTED, now, item_id))
            else:
                con.execute("UPDATE content_items SET status = ?, updated = ? WHERE id = ?", (REJECTED, now, item_id))
            store.log(con, item_id, version, user["id"], "rejected", REJECTED, comment)
        row = store.get_row(con, item_id)
        return store.row_to_item(row, full=False) | _rights(con, user, row)


@router.get("/items/{item_id}/history")
def item_history(item_id: int, user: dict = Depends(require_user)):
    with store.connect() as con:
        row = _load(con, item_id)
        if row["owner_id"] != user["id"] and not permissions.can_review(con, user, dict(row)):
            raise AppError("forbidden", "You do not have access to this history.", 403)
        reviews = [dict(r) for r in con.execute("SELECT * FROM content_reviews WHERE item_id = ? ORDER BY id", (item_id,))]
        versions = [dict(r) for r in con.execute("SELECT version, title, editor_id, created FROM content_versions "
                                                  "WHERE item_id = ? ORDER BY version", (item_id,))]
        names = _names(con, [r["reviewer_id"] for r in reviews] + [v["editor_id"] for v in versions])
    for r in reviews:
        r["changes"] = json.loads(r.pop("changes_json")) if r.get("changes_json") else None
        r["by"] = names.get(r["reviewer_id"], "Automated" if r["reviewer_id"] is None else "")
    for v in versions:
        v["by"] = names.get(v["editor_id"], "")
    return {"item_id": item_id, "reviews": reviews, "versions": versions}


@router.get("/items/{item_id}/versions/{version}")
def item_version(item_id: int, version: int, user: dict = Depends(require_user)):
    with store.connect() as con:
        row = _load(con, item_id)
        if row["owner_id"] != user["id"] and not permissions.can_review(con, user, dict(row)):
            raise AppError("forbidden", "You do not have access to this content.", 403)
        v = con.execute("SELECT * FROM content_versions WHERE item_id = ? AND version = ?", (item_id, version)).fetchone()
    if not v:
        raise AppError("not_found", "No such version.", 404)
    return {"item_id": item_id, "version": version, "title": v["title"], "body": json.loads(v["body_json"])}


@router.post("/items/{item_id}/assignments")
def assign_item(item_id: int, req: AssignRequest, request: Request, user: dict = Depends(require_teacher)):
    _csrf(request)
    with store.connect() as con:
        row = _load(con, item_id)
        permissions.require_reviewer(con, user, dict(row))
        if not permissions.owns_class(con, user, req.class_id):
            raise AppError("forbidden", "You can assign content only to your own classes.", 403)
        if row["approved_version"] is None:
            raise AppError("not_approved", "Approve this content before assigning it to a class.", 409)
        con.execute("INSERT OR IGNORE INTO content_assignments(item_id, class_id, assigned_by, created) VALUES(?,?,?,?)",
                    (item_id, req.class_id, user["id"], time.time()))
        store.log(con, item_id, row["version"], user["id"], "assigned", row["status"], changes={"class_id": req.class_id})
    return {"ok": True}


@router.delete("/items/{item_id}/assignments/{class_id}")
def unassign_item(item_id: int, class_id: int, request: Request, user: dict = Depends(require_teacher)):
    _csrf(request)
    with store.connect() as con:
        row = _load(con, item_id)
        if not permissions.owns_class(con, user, class_id):
            raise AppError("forbidden", "You can change only your own classes.", 403)
        con.execute("DELETE FROM content_assignments WHERE item_id = ? AND class_id = ?", (item_id, class_id))
        store.log(con, item_id, row["version"], user["id"], "unassigned", row["status"], changes={"class_id": class_id})
    return {"ok": True}


@router.delete("/items/{item_id}")
def delete_item(item_id: int, request: Request, user: dict = Depends(require_user)):
    _csrf(request)
    with store.connect() as con:
        row = _load(con, item_id)
        if row["owner_id"] != user["id"]:
            raise AppError("forbidden", "Only the author can delete this content.", 403)
        con.execute("DELETE FROM content_items WHERE id = ?", (item_id,))
    if row["kind"] == "model3d":  # its GLB files go with it
        from app.modelgen.service import prune_orphans  # local import: avoids a circular import at startup
        prune_orphans()
    return {"ok": True}


# ------------------------------------------------------------------ translation accuracy: glossary and reports
# The glossary and the translation feedback belong to the Translation module. They are edited here because only this
# module knows who is a teacher. Education still runs without the Translation module; these routes then say so.
PRD_TERMS = ["friction", "force", "motion", "gravity", "energy", "pressure", "acceleration", "photosynthesis",
             "respiration"]


def _translation_module(name: str):
    try:
        return __import__(f"phase1_translation.app.{name}", fromlist=[name])
    except ImportError:
        raise AppError("translation_module_unavailable",
                       "The translation module is not loaded in this server. Use the unified server on port 8000.", 503)


class TermEdit(BaseModel):
    term: str = Field(min_length=1, max_length=60)
    subject: str = Field(min_length=1, max_length=40)
    language: str
    text: str = Field(min_length=1, max_length=120)
    status: Literal["reviewed", "unreviewed"] = "unreviewed"
    definition: Optional[str] = Field(default=None, max_length=300)

    @field_validator("language")
    @classmethod
    def _lang(cls, v: str) -> str:
        v = _language(v)
        if v == "en":
            raise ValueError("Glossary terms are English terms with equivalents in other languages.")
        return v


@router.get("/glossary")
def glossary_entries(user: dict = Depends(require_user), language: Optional[str] = Query(default=None, max_length=8)):
    g = _translation_module("glossary")
    items = g.entries()
    langs = [language] if language else sorted({l for e in items for l in e.get("targets", {})})
    out = [{"term": e["term"], "subject": e["subject"], "definition": e.get("definition", ""),
            "targets": {l: {"text": e["targets"].get(l), "reviewed": g.is_reviewed(e, l) if e["targets"].get(l) else False,
                            "reviewed_by": (e.get("reviewed_by") or {}).get(l)} for l in langs}}
           for e in items]
    coverage = {l: {"terms": sum(1 for e in out if e["targets"][l]["text"]),
                    "reviewed": sum(1 for e in out if e["targets"][l]["reviewed"])} for l in langs}
    present = {e["term"].lower() for e in items}
    return {"entries": out, "languages": langs, "coverage": coverage,
            "core_terms": [{"term": t, "in_glossary": t in present} for t in PRD_TERMS],
            "note": "Only terms a teacher marked reviewed are given to the AI. Others are flagged for checking only."}


@router.put("/glossary")
def glossary_save(req: TermEdit, request: Request, user: dict = Depends(require_teacher)):
    _csrf(request)
    g = _translation_module("glossary")
    e = g.save_term(term=req.term, subject=req.subject, language=req.language, text=req.text, status=req.status,
                    reviewer=user["name"], definition=req.definition)
    return {"term": e["term"], "subject": e["subject"], "language": req.language, "text": e["targets"][req.language],
            "reviewed": g.is_reviewed(e, req.language)}


@router.get("/translation-reports")
def translation_reports(user: dict = Depends(require_teacher), limit: int = Query(default=50, ge=1, le=200)):
    fb = _translation_module("feedback")
    return {"reports": fb.recent(limit), "summary": fb.summary(),
            "note": "Reports from the Translator's “Flag as inaccurate”. They hold no name or address."}
