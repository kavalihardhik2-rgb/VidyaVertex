"""Generic 3D challenge engine (PRD 9.4).

Challenges are built from a model's catalogue metadata (its hotspots and questions), so every model gets them with no
per-model game code:
  discover  "Find the nucleus": tap the right part on the model
  match     match each part with what it does
  quiz      the model's own questions

A round is a signed token that says which parts or questions were asked and in what order. The answers are checked here,
on the server, and only a completed, checked round is recorded as progress. The token stops a client from inventing its
own easier round; it does not stop someone reading the page's code, which any client-side game allows.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import random
import secrets
import time

from vidya_shared.errors import AppError

MODES = ("discover", "match", "quiz")
ROUND_SECONDS = 2 * 60 * 60
_SECRET = (os.getenv("CHALLENGE_SECRET") or secrets.token_hex(32)).encode()
_checked: dict[str, float] = {}  # round id -> time checked; a round's answers are shown once, so it is checked once


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: dict) -> str:
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new(_SECRET, body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def _open(token: str) -> dict:
    try:
        body, sig = token.split(".", 1)
        good = _b64(hmac.new(_SECRET, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            raise ValueError
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        raise AppError("invalid_round", "This challenge round is not valid. Start a new one.", 422)
    if time.time() - payload["t"] > ROUND_SECONDS:
        raise AppError("round_expired", "This challenge round has expired. Start a new one.", 422)
    return payload


def _option_id(round_id: str, hotspot_id: str) -> str:
    return _b64(hmac.new(_SECRET, f"{round_id}:{hotspot_id}".encode(), hashlib.sha256).digest())[:10]


def new_round(model: dict, mode: str, texts: dict | None = None, size: int = 5) -> dict:
    """Build a round. `texts` may carry the labels and insights in the language the student is reading
    ({hotspot_id: {"label", "insight"}}); it only changes what is shown, never what counts as correct."""
    if mode not in MODES:
        raise AppError("invalid_mode", f"Mode must be one of {', '.join(MODES)}.", 422)
    hotspots = model["hotspots"]
    texts = texts or {}
    rng = random.Random(secrets.randbits(64))
    rid = secrets.token_hex(6)

    def shown(h, key):
        t = texts.get(h["id"], {})
        return (t.get(key) or h[key])[:300]

    if mode == "discover":
        picked = rng.sample(hotspots, min(size, len(hotspots)))
        items = [{"n": i, "find": h["id"], "prompt_label": shown(h, "label")} for i, h in enumerate(picked)]
        payload = {"m": model["id"], "mode": mode, "t": time.time(), "r": rid, "a": [h["id"] for h in picked]}
        return {"mode": mode, "round": _sign(payload), "items": items,
                "instructions": "Tap the part on the model, or choose it from the list of parts."}

    if mode == "match":
        picked = rng.sample(hotspots, min(size, len(hotspots)))
        options = [{"id": _option_id(rid, h["id"]), "text": shown(h, "insight")} for h in picked]
        rng.shuffle(options)
        items = [{"n": i, "part": h["id"], "label": shown(h, "label")} for i, h in enumerate(picked)]
        payload = {"m": model["id"], "mode": mode, "t": time.time(), "r": rid, "a": [h["id"] for h in picked]}
        return {"mode": mode, "round": _sign(payload), "items": items, "options": options,
                "instructions": "Match each part with what it does."}

    qs = model["questions"]
    order = rng.sample(range(len(qs)), len(qs))
    items = [{"n": i, "question_index": qi} for i, qi in enumerate(order)]
    payload = {"m": model["id"], "mode": mode, "t": time.time(), "r": rid, "a": order}
    return {"mode": mode, "round": _sign(payload), "items": items,
            "instructions": "Answer each question. You can use the model to help."}


def check_round(model: dict, round_token: str, answers: list) -> dict:
    p = _open(round_token)
    if p["m"] != model["id"]:
        raise AppError("invalid_round", "This round belongs to a different model.", 422)
    expected = p["a"]
    if len(answers) != len(expected):
        raise AppError("invalid_answers", f"Answer all {len(expected)} items before checking.", 422)
    now = time.time()
    for rid in [r for r, t in _checked.items() if now - t > ROUND_SECONDS]:
        del _checked[rid]
    if p["r"] in _checked:
        raise AppError("round_used", "This round has already been checked. Start a new one.", 409)
    _checked[p["r"]] = now
    results = []
    if p["mode"] == "discover":
        for want, got in zip(expected, answers):
            results.append({"correct": got == want, "expected": want})
    elif p["mode"] == "match":
        for want, got in zip(expected, answers):
            results.append({"correct": got == _option_id(p["r"], want), "expected": _option_id(p["r"], want)})
    else:
        for qi, got in zip(expected, answers):
            q = model["questions"][qi]
            results.append({"correct": got == q["answer"], "expected": q["answer"], "hotspot": q.get("hotspot")})
    score = sum(r["correct"] for r in results)
    return {"mode": p["mode"], "round_id": p["r"], "score": score, "total": len(results), "results": results}
