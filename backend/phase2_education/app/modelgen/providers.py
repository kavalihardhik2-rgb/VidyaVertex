"""AI text-to-3D provider adapter (method C).

A text-to-image model does not make a 3D model, and Gemini (the text AI this app uses) cannot output geometry. Real
AI 3D generation needs a dedicated text-to-3D service (for example Meshy, Tripo3D or Stability's 3D models) with its
own account and key. None is configured for this project, so method C reports "not configured" and the generator
offers an existing model, a clearly labelled 2D explanation, or a retry instead. Nothing is faked.

To add a provider: implement Text3DProvider.generate() so it returns real GLB bytes, register it in _ADAPTERS, and
set MODELGEN_3D_PROVIDER and MODELGEN_3D_API_KEY in backend/.env. The pipeline validates whatever it returns.
"""
from __future__ import annotations

import os
from typing import Optional, Protocol


class Text3DProvider(Protocol):
    name: str

    async def generate(self, prompt: str) -> bytes:
        """Return a self-contained GLB file for the prompt, or raise AppError."""
        ...


_ADAPTERS: dict[str, type] = {}  # e.g. {"meshy": MeshyProvider} once an account exists
_override: Optional[Text3DProvider] = None


def set_text3d_override(provider: Optional[Text3DProvider]) -> None:
    """Tests only: a test double that returns GLB bytes."""
    global _override
    _override = provider


def get_text3d_provider() -> Optional[Text3DProvider]:
    if _override is not None:
        return _override
    name = os.getenv("MODELGEN_3D_PROVIDER", "").strip().lower()
    key = os.getenv("MODELGEN_3D_API_KEY", "").strip()
    adapter = _ADAPTERS.get(name)
    return adapter(key) if adapter and key else None


def status() -> dict:
    p = get_text3d_provider()
    if p is not None:
        return {"configured": True, "provider": p.name}
    name = os.getenv("MODELGEN_3D_PROVIDER", "").strip()
    reason = ("No AI text-to-3D service is configured." if not name else
              f"'{name}' is not a supported text-to-3D provider yet." if name.lower() not in _ADAPTERS else
              "MODELGEN_3D_API_KEY is empty.")
    return {"configured": False, "provider": None, "reason": reason}
