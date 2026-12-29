"""Which of Vidya Vertex's languages LiveTalk offers.

A language is offered only when (1) it is in the project's language registry, (2) the speech-translation provider
documents it, and (3) it is not excluded by LIVETALK_LANGUAGES. The provider accepts unknown language codes without
an error and then produces nothing useful, so this list is enforced on the server, not just in the browser.

The model translates from any supported spoken language into the listener's language, so every pair of offered
languages works in both directions.
"""
from __future__ import annotations

from vidya_shared.language_registry import registry

from .config import get_livetalk_settings

# Gemini Live Translate's documented languages, as project code -> provider (BCP-47) code. Only languages that also
# appear in the project registry matter; the provider supports 70+ others.
GEMINI_LANGUAGES = {
    "en": "en", "hi": "hi", "kn": "kn", "te": "te", "ta": "ta", "ml": "ml", "bn": "bn", "mr": "mr", "gu": "gu",
    "pa": "pa", "ur": "ur", "ne": "ne", "sd": "sd",
    "fr": "fr", "es": "es", "de": "de", "ja": "ja", "zh": "zh-Hans", "ar": "ar",
}

# Languages checked end to end against the live provider (speech in, translated speech and captions out) with
# scripts/livetalk_language_check.py. Others the provider documents are shown as "not yet checked".
VERIFIED = {"en", "hi", "kn", "te", "ta", "ml", "bn", "mr", "gu", "pa", "ur", "ne", "fr", "es", "de", "ja", "zh", "ar"}


def provider_code(code: str) -> str:
    return GEMINI_LANGUAGES[code]


def offered_languages() -> list[dict]:
    allowed = set(get_livetalk_settings().languages)
    out = []
    for lang in registry.all_languages():
        code = lang["code"]
        if code not in GEMINI_LANGUAGES or (allowed and code not in allowed):
            continue
        out.append({"code": code, "name": lang["name"], "native_name": lang["native_name"], "bcp47": lang["bcp47"],
                    "rtl": bool(lang.get("rtl")), "status": "verified" if code in VERIFIED else "not_tested"})
    return out


def unsupported_languages() -> list[dict]:
    """Project languages LiveTalk cannot offer with the current provider, so the page can say so honestly."""
    offered = {lang["code"] for lang in offered_languages()}
    return [{"code": lang["code"], "name": lang["name"]} for lang in registry.all_languages() if lang["code"] not in offered]


def is_offered(code: str) -> bool:
    return any(lang["code"] == code for lang in offered_languages())
