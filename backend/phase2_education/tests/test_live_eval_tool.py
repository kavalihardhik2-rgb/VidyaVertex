"""The content live-evaluation script refuses to report test-double output as a live result."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import live_eval  # noqa: E402


def test_refuses_without_real_provider(fake):
    with pytest.raises(SystemExit) as e:
        asyncio.run(live_eval.main(["--only", "content", "--limit", "1"]))
    assert "not a real model" in str(e.value)


def test_content_dataset_is_well_formed():
    import json
    cases = json.loads((live_eval.EVAL_DIR / "content_eval.json").read_text(encoding="utf-8"))["cases"]
    assert len(cases) >= 10 and all({"subject", "topic", "grade", "language"} <= set(c) for c in cases)
