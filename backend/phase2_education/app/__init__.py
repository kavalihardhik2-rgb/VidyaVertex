"""Education package. The unified backend entry point is app.unified_main:app on port 8000.
"""
import sys
from pathlib import Path

_PHASE_DIR = Path(__file__).resolve().parents[1]
_SHARED = _PHASE_DIR.parent / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from vidya_shared.env import load_phase_env  # noqa: E402

load_phase_env(_PHASE_DIR)
