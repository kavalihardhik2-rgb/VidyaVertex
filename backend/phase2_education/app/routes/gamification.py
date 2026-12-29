"""Student rewards derived from recorded learning results.

3D model challenges are graded and recorded by the server. STEM Lab practice (each answer is checked by the
server) and village checks are recorded as a round score. Every correct answer is worth 10 XP.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.accounts import store
from app.routes.accounts import require_student
from app.stem.content import CHARACTERS

router = APIRouter(prefix="/api/gamification", tags=["gamification"])

XP_PER_CORRECT = 10
STEM_KINDS = ("stem_practice", "village_check")


def _perfect(row) -> bool:
    return row["total"] > 0 and row["score"] == row["total"]


@router.get("/profile")
def profile(user: dict = Depends(require_student)):
    with store.connect() as con:
        rows = con.execute(
            "SELECT kind, score, total, topic FROM results WHERE user_id = ? AND kind IN (?, ?, ?) ORDER BY created",
            (user["id"], "model_challenge", *STEM_KINDS),
        ).fetchall()

    model_rows = [row for row in rows if row["kind"] == "model_challenge"]
    stem_rows = [row for row in rows if row["kind"] == "stem_practice"]
    village_rows = [row for row in rows if row["kind"] == "village_check"]

    model_xp = sum(row["score"] * XP_PER_CORRECT for row in model_rows)
    stem_xp = sum(row["score"] * XP_PER_CORRECT for row in stem_rows + village_rows)
    experience = model_xp + stem_xp
    level = experience // 100 + 1
    unique_models = {row["topic"].rsplit(" (", 1)[0] for row in model_rows}
    unique_stem_topics = {row["topic"] for row in stem_rows}
    perfect_rounds = sum(_perfect(row) for row in model_rows)
    perfect_stem = sum(_perfect(row) for row in stem_rows)
    village_correct = sum(row["score"] for row in village_rows)

    badges = [
        # The first three keep their order: existing clients and tests index them.
        {"id": "first-model", "name": "3D Explorer", "earned": bool(model_rows)},
        {"id": "three-models", "name": "Curious Collector", "earned": len(unique_models) >= 3},
        {"id": "perfect-round", "name": "Perfect Round", "earned": perfect_rounds > 0},
        {"id": "lab-starter", "name": "Lab Starter", "earned": bool(stem_rows)},
        {"id": "sharp-mind", "name": "Sharp Mind", "earned": perfect_stem > 0},
        {"id": "topic-hopper", "name": "Topic Hopper", "earned": len(unique_stem_topics) >= 5},
        {"id": "village-scientist", "name": "Village Scientist", "earned": village_correct >= 3},
    ]
    return {
        "experience": experience,
        "level": level,
        "challenges_completed": len(model_rows),
        "perfect_rounds": perfect_rounds,
        "stem": {
            "experience": stem_xp,
            "rounds": len(stem_rows),
            "perfect_rounds": perfect_stem,
            "topics": len(unique_stem_topics),
            "village_correct": village_correct,
        },
        "badges": badges,
        "characters": [
            {"name": name, "emoji": emoji, "level": required_level, "unlocked": level >= required_level}
            for name, emoji, required_level in CHARACTERS
        ],
        "next_level_experience": level * 100,
    }
