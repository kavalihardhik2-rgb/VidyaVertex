"""LiveTalk: real-time two-way speech translation between two people. Self-contained; only the unified server
registers its router (app.unified_main)."""
from .router import router

__all__ = ["router"]
