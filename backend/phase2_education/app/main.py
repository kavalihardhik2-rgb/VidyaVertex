"""Legacy standalone Education API entry point.

The unified platform entry point is app.unified_main:app on port 8000.
Run this module only when intentionally starting the Education service alone.
It starts and works without the Translation backend (Phase 1). Translated output is optional and comes from
Phase 1 over HTTP (TRANSLATION_API_BASE_URL). OpenAPI docs: http://localhost:8002/docs
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.accounts.store import seed_demo_accounts
from app.routes.accounts import router as accounts_router
from app.routes.api import VERSION, capabilities, health
from app.routes.api import router
from app.routes.models3d import router as models3d_router
from app.routes.gamification import router as gamification_router
from app.routes.stem import router as stem_router
from vidya_shared.http_app import create_app, error_response
from vidya_shared.settings import get_settings

_UPLOAD_PATHS = ("/api/summarize/document", "/api/documents/extract")

app = create_app(
    title="Vidya Vertex Education API (Phase 2)",
    description="Lessons, worksheets, quizzes, flashcards, the learning assistant, the summariser, STEM Lab, "
                "3D Explore with challenges, and teacher/student accounts.",
    version=VERSION,
    logger="vidya.education",
    limited_prefixes=("/api/translation", "/translate", "/detect-language", "/feedback",
                      "/api/lessons", "/api/worksheets", "/api/quizzes", "/api/flashcards", "/api/assistant",
                      "/api/summarize", "/api/content", "/api/models3d", "/api/auth/register", "/api/stem/formulas",
                      "/api/stem/chem", "/api/stem/sims", "/api/classes/join",
                      # Vidya Vertex 3.0 modules
                      "/api/content-review", "/api/model-generation", "/api/simulations"),
    upload_paths=_UPLOAD_PATHS,
    upload_cap_bytes=lambda: (get_settings().max_upload_mb + 1) * 1024 * 1024,
)
# The PRD's service-level paths, alongside the existing /api/health and /api/capabilities.
app.add_api_route("/health", health, methods=["GET"])
app.add_api_route("/capabilities", capabilities, methods=["GET"])
app.include_router(router)
app.include_router(models3d_router)
app.include_router(gamification_router)
app.include_router(stem_router)
app.include_router(accounts_router)

# Vidya Vertex 3.0: AI-content verification and teacher review (new, self-contained module).
from app.review import router as review_router  # noqa: E402
app.include_router(review_router)
# Vidya Vertex 3.0: hybrid 3D model generation (new, self-contained module).
from app.modelgen.router import router as modelgen_router  # noqa: E402
app.include_router(modelgen_router)
# Vidya Vertex 3.0: Science Around My Village simulations (fixed formulas, no AI needed).
from app.simulations.router import router as simulations_router  # noqa: E402
app.include_router(simulations_router)

if os.getenv("SEED_DEMO_ACCOUNTS", "0") == "1":
    seed_demo_accounts()

_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def mount_frontend(application):
    """Serve the built React app after API routes have been registered."""
    if _DIST.is_dir() and (_DIST / "assets").is_dir():
        application.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

        @application.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str):
            if full_path.startswith("api/"):
                return error_response("not_found", "Unknown API endpoint.", 404)
            candidate = (_DIST / full_path).resolve()
            if full_path and candidate.is_file() and _DIST in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(_DIST / "index.html")


if os.getenv("VIDYA_UNIFIED_SERVER") != "1":
    mount_frontend(app)
