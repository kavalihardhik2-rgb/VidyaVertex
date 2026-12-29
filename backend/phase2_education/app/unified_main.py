"""Unified Vidya Vertex server: education and translation run in one FastAPI process.

Run from backend/phase2_education with:
    uvicorn app.unified_main:app --reload --port 8000
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Tell the translation package not to load another phase-local configuration,
# then prioritize the unified backend environment over the legacy local one.
os.environ["VIDYA_UNIFIED_SERVER"] = "1"
_BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from vidya_shared.env import load_phase_env  # noqa: E402

load_phase_env(_BACKEND_DIR, override=True)

from app.main import app, mount_frontend  # noqa: E402
from phase1_translation.app.routes import router as translation_router  # noqa: E402

app.title = "Vidya Vertex Unified API"
app.description = "Multilingual translation, education, STEM, 3D learning, and account services."

# New namespaced paths plus the original Phase 1 paths for existing clients.
app.include_router(translation_router, prefix="/api/translation")
app.include_router(translation_router)

# LiveTalk: real-time two-way speech translation (new, self-contained module).
from app.livetalk import router as livetalk_router  # noqa: E402

app.include_router(livetalk_router)
mount_frontend(app)
