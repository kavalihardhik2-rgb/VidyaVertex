"""Subject catalogue and academic-level presets (suggestions, never a limitation)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_FILE = Path(__file__).with_name("catalogue.json")


@lru_cache(maxsize=1)
def catalogue() -> dict[str, Any]:
    return json.loads(_FILE.read_text(encoding="utf-8"))


def level_for_class(grade: int) -> dict[str, Any]:
    for level in catalogue()["academic_levels"]:
        if grade in level["classes"]:
            return level
    # Outside 1-12 (future college support): treat as the most advanced level.
    return catalogue()["academic_levels"][-1]


def learner_description(grade: int) -> str:
    level = level_for_class(grade)
    return f"Class {grade} ({level['name']}). Writing guidance: {level['guidance']}"
