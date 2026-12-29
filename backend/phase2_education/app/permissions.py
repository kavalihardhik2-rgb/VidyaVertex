"""Who may do what with shared learning content (Vidya Vertex 3.0).

Built on the existing accounts (app.accounts.store): the role comes from the logged-in account on the server, never
from anything the browser sends. Every new protected route calls one of these checks; hiding a button is not security.

Rules
- Any logged-in person can create content (it starts unapproved) and see their own items.
- A teacher can review an item they own, or one owned by a student in one of their classes.
- Only teachers approve, reject or request corrections. Students never can.
- A teacher can assign an approved item only to a class they own.
- A student sees an item made by someone else only once it is teacher-approved and assigned to their class, and then
  only its approved version.
"""
from __future__ import annotations

from typing import Optional

from vidya_shared.errors import AppError


def is_teacher(user: Optional[dict]) -> bool:
    return bool(user) and user.get("role") == "teacher"


def owns_class(con, user: dict, class_id: int) -> bool:
    if not is_teacher(user):
        return False
    return con.execute("SELECT 1 FROM classes WHERE id = ? AND teacher_id = ?", (class_id, user["id"])).fetchone() is not None


def teacher_of_student(con, teacher: dict, student_id: int) -> bool:
    if not is_teacher(teacher):
        return False
    return con.execute("SELECT 1 FROM memberships m JOIN classes c ON c.id = m.class_id "
                       "WHERE m.student_id = ? AND c.teacher_id = ?", (student_id, teacher["id"])).fetchone() is not None


def can_review(con, user: dict, item: dict) -> bool:
    """Teachers review their own items and items from students in their classes."""
    if not is_teacher(user):
        return False
    return item["owner_id"] == user["id"] or teacher_of_student(con, user, item["owner_id"])


def student_class_id(con, user: dict) -> Optional[int]:
    row = con.execute("SELECT class_id FROM memberships WHERE student_id = ?", (user["id"],)).fetchone()
    return row["class_id"] if row else None


def assigned_to_my_class(con, user: dict, item_id: int) -> bool:
    class_id = student_class_id(con, user)
    if class_id is None:
        return False
    return con.execute("SELECT 1 FROM content_assignments WHERE item_id = ? AND class_id = ?",
                       (item_id, class_id)).fetchone() is not None


def require_reviewer(con, user: dict, item: dict) -> None:
    if not is_teacher(user):
        raise AppError("forbidden", "Only teachers can review content.", 403)
    if not can_review(con, user, item):
        raise AppError("forbidden", "You can review only your own content and content from students in your classes.", 403)
