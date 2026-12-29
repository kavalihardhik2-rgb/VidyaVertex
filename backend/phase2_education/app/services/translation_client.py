"""Translation service bridge.

Unified mode makes in-process service calls. The legacy standalone Education app can still call the Translation
service over HTTP using TRANSLATION_API_BASE_URL.
"""
from __future__ import annotations

import os

import httpx

from vidya_shared.errors import AppError
from vidya_shared.settings import get_settings
from vidya_shared.structure import same_shape

UNAVAILABLE = ("The translation service is not running, so this content is shown in its original language only. "
               "Start the unified Vidya Vertex backend to translate it.")


def _unified_translation_service():
    if os.getenv("VIDYA_UNIFIED_SERVER") != "1":
        return None
    from phase1_translation.app import service
    return service


async def _post(path: str, body: dict) -> dict:
    s = get_settings()
    url = f"{s.translation_api_base_url}{path}"
    try:
        async with httpx.AsyncClient(timeout=s.translation_api_timeout_seconds) as client:
            resp = await client.post(url, json=body)
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError):
        raise AppError("translation_unavailable", UNAVAILABLE, 503)
    except httpx.TimeoutException:
        raise AppError("translation_timeout", "The translation service took too long to answer. Try again.", 504)
    try:
        data = resp.json()
    except ValueError:
        raise AppError("translation_unavailable", UNAVAILABLE, 503)
    if resp.status_code >= 400:
        err = data.get("error", {}) if isinstance(data, dict) else {}
        raise AppError(err.get("code", "translation_failed"), err.get("message", "Translation failed."),
                       resp.status_code, err.get("details"))
    return data


async def status() -> dict:
    """Is Phase 1 reachable? Used by the Education health endpoint; never raises."""
    if _unified_translation_service() is not None:
        return {"url": "in-process", "reachable": True}
    s = get_settings()
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{s.translation_api_base_url}/health")
        return {"url": s.translation_api_base_url, "reachable": resp.status_code == 200}
    except httpx.HTTPError:
        return {"url": s.translation_api_base_url, "reachable": False}


async def translate_text(text: str, source_language: str, target_language: str, **context) -> dict:
    service = _unified_translation_service()
    if service is not None:
        return await service.translate_text(text, source_language, target_language, **context)
    return await _post("/translate", {"text": text, "source_language": source_language,
                                      "target_language": target_language, **context})


async def translate_structured(data: dict, target_language: str, grade: int, model_cls, allow_untested: bool = False):
    """Translate a JSON object through Phase 1, then validate it against this service's own schema and shape.
    Returns (validated model instance, meta dict)."""
    service = _unified_translation_service()
    if service is not None:
        reply = await service.translate_structured(data, target_language, grade, allow_untested)
    else:
        reply = await _post("/translate/structured", {"data": data, "target_language": target_language, "grade": grade,
                                                      "allow_untested": allow_untested})
    try:
        out = model_cls.model_validate(reply["content"])
    except Exception:
        raise AppError("translation_mismatch", "The translation came back incomplete. Please try again.", 502)
    diff = same_shape(model_cls.model_validate(data).model_dump(), out.model_dump())
    if diff:
        raise AppError("translation_mismatch", f"The translation came back with a different structure "
                       f"({diff.lstrip('.')}). Please try again.", 502)
    return out, reply["meta"]
