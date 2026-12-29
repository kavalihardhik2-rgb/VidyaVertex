"""Storage for shared learning content, its versions, review history and class assignments.

Uses the existing accounts database (app.accounts.store, data/vidya.db). Migration: four NEW tables, created with
CREATE TABLE IF NOT EXISTS the first time this module connects. No existing table or row is changed.
Rollback: stop the server and drop the four tables (see docs/UPGRADE_V3.md); accounts, classes and progress are kept.
Deleting an account deletes the content it owns (ON DELETE CASCADE), like its progress today.
"""
from __future__ import annotations

import json
import time
from contextlib import contextmanager
from typing import Any, Optional

from app.accounts import store as accounts

SCHEMA = """
CREATE TABLE IF NOT EXISTS content_items(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, subject TEXT, grade INTEGER,
  language TEXT NOT NULL, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  status TEXT NOT NULL, version INTEGER NOT NULL, body_json TEXT NOT NULL, source_text TEXT,
  checks_json TEXT, approved_version INTEGER, approved_title TEXT, approved_body_json TEXT,
  created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS content_versions(
  item_id INTEGER NOT NULL REFERENCES content_items(id) ON DELETE CASCADE, version INTEGER NOT NULL,
  title TEXT NOT NULL, body_json TEXT NOT NULL, editor_id INTEGER, created REAL NOT NULL,
  PRIMARY KEY(item_id, version));
CREATE TABLE IF NOT EXISTS content_reviews(
  id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  version INTEGER NOT NULL, reviewer_id INTEGER, action TEXT NOT NULL, status TEXT NOT NULL, comment TEXT,
  changes_json TEXT, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS content_assignments(
  item_id INTEGER NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
  assigned_by INTEGER NOT NULL, created REAL NOT NULL, PRIMARY KEY(item_id, class_id));
CREATE INDEX IF NOT EXISTS idx_content_owner ON content_items(owner_id, updated);
CREATE INDEX IF NOT EXISTS idx_content_status ON content_items(status, updated);
CREATE INDEX IF NOT EXISTS idx_reviews_item ON content_reviews(item_id, created);
"""

_ready: set[str] = set()


@contextmanager
def connect():
    """The accounts database, with the content tables created on first use."""
    with accounts.connect() as con:
        key = str(accounts.db_path())
        if key not in _ready:
            con.executescript(SCHEMA)
            _ready.add(key)
        yield con


def reset_for_tests() -> None:
    _ready.clear()


def _loads(text: Optional[str]) -> Any:
    return json.loads(text) if text else None


def row_to_item(row, *, full: bool = True) -> dict:
    d = dict(row)
    item = {k: d[k] for k in ("id", "kind", "title", "subject", "grade", "language", "owner_id", "status",
                              "version", "approved_version", "created", "updated")}
    item["checks"] = _loads(d.get("checks_json"))
    if full:
        item["body"] = _loads(d["body_json"])
        item["source_text"] = d.get("source_text")
    return item


def approved_view(row) -> dict:
    """What a student sees: only the last teacher-approved version."""
    d = dict(row)
    return {"id": d["id"], "kind": d["kind"], "title": d["approved_title"], "subject": d["subject"],
            "grade": d["grade"], "language": d["language"], "status": "TEACHER_APPROVED",
            "version": d["approved_version"], "body": _loads(d["approved_body_json"]), "updated": d["updated"]}


def get_row(con, item_id: int):
    return con.execute("SELECT * FROM content_items WHERE id = ?", (item_id,)).fetchone()


def log(con, item_id: int, version: int, reviewer_id: Optional[int], action: str, status: str,
        comment: Optional[str] = None, changes: Any = None) -> None:
    con.execute("INSERT INTO content_reviews(item_id, version, reviewer_id, action, status, comment, changes_json, created) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (item_id, version, reviewer_id, action, status, comment,
                 json.dumps(changes, ensure_ascii=False) if changes is not None else None, time.time()))


def save_version(con, item_id: int, version: int, title: str, body: Any, editor_id: Optional[int]) -> None:
    con.execute("INSERT INTO content_versions(item_id, version, title, body_json, editor_id, created) VALUES(?,?,?,?,?,?)",
                (item_id, version, title, json.dumps(body, ensure_ascii=False), editor_id, time.time()))
