"""Central language capability registry.

Every screen and service asks this module whether a language/capability is usable.
Nothing else in the codebase should hard-code which languages work.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from vidya_shared.errors import UnsupportedLanguage

STATUSES = ("verified", "tested", "experimental", "not_tested", "unavailable")
USABLE = {"verified", "tested", "experimental"}
_REGISTRY_FILE = Path(__file__).with_name("languages.json")


@lru_cache(maxsize=1)
def _load() -> dict[str, Any]:
    data = json.loads(_REGISTRY_FILE.read_text(encoding="utf-8"))
    for lang in data["languages"]:
        for cap, status in lang["capabilities"].items():
            if status not in STATUSES:
                raise ValueError(f"Invalid status {status!r} for {lang['code']}.{cap}")
    return data


def all_languages() -> list[dict[str, Any]]:
    return _load()["languages"]


def capability_definitions() -> dict[str, str]:
    return _load()["capability_definitions"]


def get_language(code: str) -> dict[str, Any] | None:
    code = (code or "").strip().lower()
    for lang in all_languages():
        if lang["code"] == code:
            return lang
    return None


def language_name(code: str) -> str:
    lang = get_language(code)
    return lang["name"] if lang else code


def status_of(code: str, capability: str) -> str:
    lang = get_language(code)
    if not lang:
        return "unavailable"
    return lang["capabilities"].get(capability, "unavailable")


def require(code: str, capability: str, allow_untested: bool = False) -> str:
    """Raise UnsupportedLanguage unless the capability may be used.

    verified/tested/experimental are always allowed. not_tested is allowed only when the user has
    explicitly opted in (allow_untested). unavailable is never allowed.
    Returns the status so callers can surface it to the user.
    """
    lang = get_language(code)
    if not lang:
        raise UnsupportedLanguage(f"'{code}' is not in the Vidya Vertex language catalogue.")
    status = lang["capabilities"].get(capability, "unavailable")
    if status in USABLE:
        return status
    if status == "not_tested" and allow_untested:
        return status
    if status == "not_tested":
        raise UnsupportedLanguage(
            f"{lang['name']} has not been tested for this feature yet. "
            "You can enable untested languages in Language Settings at your own risk.",
            {"language": code, "capability": capability, "status": status},
        )
    raise UnsupportedLanguage(
        f"This feature is not available for {lang['name']}.",
        {"language": code, "capability": capability, "status": status},
    )
