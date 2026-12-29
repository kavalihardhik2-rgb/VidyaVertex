"""LiveTalk tests. MockProvider is a TEST DOUBLE: it proves the room, relay and error handling logic without a real
provider. It does not prove translation quality; that needs the live check (scripts/livetalk_live_check.py) and real
microphones on two devices."""
from __future__ import annotations

import asyncio
import base64
import json

import pytest
from fastapi.testclient import TestClient
from websockets.exceptions import ConnectionClosed

from app.livetalk import audio, provider as provider_mod, room_manager
from app.livetalk.config import reset_livetalk_settings
from app.livetalk.provider import LiveTalkError, TranslationEvent

H = {"X-Requested-With": "vidya"}
SPEECH = (1000).to_bytes(2, "little", signed=True) * 1600  # 100 ms of non-silent 16 kHz audio
TRANSLATED = (2000).to_bytes(2, "little", signed=True) * 2400  # 100 ms of 24 kHz audio


class MockStream:
    def __init__(self, target, on_event):
        self.target, self.on_event = target, on_event
        self.frames, self.ended, self.closed = 0, 0, False

    async def send_audio(self, pcm):
        self.frames += 1
        await self.on_event(TranslationEvent("heard", f"heard{self.frames}", language="xx"))
        await self.on_event(TranslationEvent("said", f"said{self.frames}->{self.target}", language=self.target))
        await self.on_event(TranslationEvent("audio", TRANSLATED))

    async def end_audio(self):
        self.ended += 1

    async def close(self):
        self.closed = True


class MockProvider:
    name, model = "mock", "mock-translate"

    def __init__(self):
        self.streams: list[MockStream] = []
        self.fail_with: LiveTalkError | None = None

    async def open_stream(self, *, target_language, on_event):
        if self.fail_with:
            raise self.fail_with
        s = MockStream(target_language, on_event)
        self.streams.append(s)
        return s


@pytest.fixture
def lt(monkeypatch):
    monkeypatch.setenv("LIVETALK_RECONNECT_GRACE_SECONDS", "0")
    reset_livetalk_settings()
    room_manager.rooms.rooms.clear()
    room_manager.rooms._requests.clear()
    mock = MockProvider()
    provider_mod.set_speech_provider_override(mock)
    # A small app with only the LiveTalk router. Importing app.unified_main here would load backend/.env (with real
    # keys) into the test process; test_livetalk_is_registered_in_unified_server checks that in a subprocess instead.
    from app.livetalk import router
    from vidya_shared.http_app import create_app
    app = create_app(title="LiveTalk test", description="", version="test", logger="vidya.test")
    app.include_router(router)
    with TestClient(app) as c:
        c.open_sockets = []
        try:
            yield c, mock
        finally:
            for ws in reversed(c.open_sockets):
                try:
                    ws.__exit__(None, None, None)
                except Exception:
                    pass
    provider_mod.set_speech_provider_override(None)
    room_manager.rooms.rooms.clear()
    reset_livetalk_settings()


def create(c, speak="en", listen="en", name="Asha"):
    r = c.post("/api/livetalk/rooms", json={"name": name, "speak": speak, "listen": listen}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def join(c, room_id, speak="kn", listen="kn", name="Ravi"):
    return c.post(f"/api/livetalk/rooms/{room_id}/join", json={"name": name, "speak": speak, "listen": listen}, headers=H)


def connect(c, seat):
    ws = c.websocket_connect(f"/api/livetalk/ws/{seat['room_id']}")
    sock = ws.__enter__()
    c.open_sockets.append(ws)
    sock.send_text(json.dumps({"type": "hello", "token": seat["token"]}))
    welcome = sock.receive_json()
    assert welcome["type"] == "welcome", welcome
    return ws, sock, welcome


def until(sock, pred, limit=30):
    """Read messages until one matches; returns (match, everything read)."""
    seen = []
    for _ in range(limit):
        msg = sock.receive()
        if msg.get("bytes") is not None:
            item = {"type": "audio", "bytes": msg["bytes"]}
        else:
            item = json.loads(msg["text"])
        seen.append(item)
        if pred(item):
            return item, seen
    raise AssertionError(f"no matching message in {seen}")


# ------------------------------------------------------------------ HTTP
def test_config_lists_only_supported_project_languages(lt):
    c, _ = lt
    cfg = c.get("/api/livetalk/config").json()
    codes = {lang["code"] for lang in cfg["languages"]}
    assert {"en", "kn", "hi", "te", "ta"} <= codes
    assert "or" not in codes and "or" in {lang["code"] for lang in cfg["unsupported_languages"]}
    assert cfg["configured"] is True and cfg["max_participants"] == 2
    assert "key" not in json.dumps(cfg).lower()


def test_config_respects_language_allowlist(lt, monkeypatch):
    c, _ = lt
    monkeypatch.setenv("LIVETALK_LANGUAGES", "en,kn")
    reset_livetalk_settings()
    assert [lang["code"] for lang in c.get("/api/livetalk/config").json()["languages"]] == ["en", "kn"]
    assert c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "hi"}, headers=H).status_code == 422


def test_create_requires_app_header_and_supported_languages(lt):
    c, _ = lt
    assert c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "kn"}).status_code == 403
    r = c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "or"}, headers=H)
    assert r.status_code == 422 and r.json()["error"]["code"] == "unsupported_language"


def test_not_configured_without_key(lt, monkeypatch):
    c, _ = lt
    provider_mod.set_speech_provider_override(None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LIVETALK_API_KEY", raising=False)
    reset_livetalk_settings()
    assert c.get("/api/livetalk/config").json()["configured"] is False
    r = c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "kn"}, headers=H)
    assert r.status_code == 503 and r.json()["error"]["code"] == "livetalk_not_configured"


def test_room_codes_capacity_and_invalid_code(lt):
    c, _ = lt
    seat = create(c)
    assert len(seat["room_id"]) == 6 and seat["token"]
    assert join(c, seat["room_id"].lower()).status_code == 200  # codes are case-insensitive
    r = join(c, seat["room_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "room_full"
    r = join(c, "ZZZZZZ")
    assert r.status_code == 404 and r.json()["error"]["code"] == "room_not_found"


def test_room_request_rate_limit(lt, monkeypatch):
    c, _ = lt
    monkeypatch.setenv("LIVETALK_ROOM_REQUESTS_PER_MINUTE", "2")
    monkeypatch.setenv("LIVETALK_MAX_ROOMS_PER_CLIENT", "10")
    reset_livetalk_settings()
    create(c)
    create(c)
    r = c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "kn"}, headers=H)
    assert r.status_code == 429


def test_require_login_setting(lt, monkeypatch):
    c, _ = lt
    monkeypatch.setenv("LIVETALK_REQUIRE_LOGIN", "1")
    reset_livetalk_settings()
    r = c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "kn"}, headers=H)
    assert r.status_code == 401 and r.json()["error"]["code"] == "not_logged_in"


# ------------------------------------------------------------------ WebSocket
def test_wrong_token_is_refused(lt):
    c, _ = lt
    seat = create(c)
    with c.websocket_connect(f"/api/livetalk/ws/{seat['room_id']}") as ws:
        ws.send_text(json.dumps({"type": "hello", "token": "not-the-token"}))
        msg = ws.receive_json()
        assert msg["type"] == "error" and msg["code"] == "not_in_room"


def test_two_way_translation_is_relayed_to_the_other_person(lt):
    c, mock = lt
    # Each person's speech is translated into the OTHER person's listening language.
    host = create(c, speak="en", listen="en")
    guest = join(c, host["room_id"], speak="kn", listen="kn").json()
    hws, h, hw = connect(c, host)
    gws, g, gw = connect(c, guest)
    assert gw["peer"]["speak"] == "en" and gw["peer"]["connected"] is True
    until(h, lambda m: m["type"] == "peer" and m["event"] == "connected")

    # Host speaks English: the stream targets the guest's language and the audio goes to the guest only.
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    audio_msg, seen = until(g, lambda m: m["type"] == "audio")
    assert audio_msg["bytes"] == TRANSLATED
    assert {"type": "caption", "who": "peer", "kind": "said", "text": "said1->kn"}.items() <= next(
        m for m in seen if m.get("kind") == "said").items()
    mine, _ = until(h, lambda m: m.get("type") == "caption" and m["kind"] == "said")
    assert mine["who"] == "me"

    # Guest speaks Kannada at the same time: a second, independent stream into English for the host.
    g.send_text(json.dumps({"type": "mic", "on": True}))
    g.send_bytes(SPEECH)
    audio_msg, _ = until(h, lambda m: m["type"] == "audio")
    assert audio_msg["bytes"] == TRANSLATED
    assert sorted(s.target for s in mock.streams) == ["en", "kn"]

    h.send_text(json.dumps({"type": "end"}))
    left, _ = until(g, lambda m: m["type"] == "peer" and m["event"] == "left")
    assert left["peer"]["role"] == "host"
    assert next(s for s in mock.streams if s.target == "kn").closed
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


def test_audio_waits_for_the_other_person(lt):
    c, mock = lt
    host = create(c)
    ws, h, _ = connect(c, host)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    notice, _ = until(h, lambda m: m["type"] == "notice")
    assert notice["code"] == "waiting_for_peer" and mock.streams == []
    ws.__exit__(None, None, None)


def test_muted_mic_audio_is_not_translated(lt):
    c, mock = lt
    host = create(c)
    guest = join(c, host["room_id"]).json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_bytes(SPEECH)  # mic never switched on
    h.send_text(json.dumps({"type": "ping"}))
    until(h, lambda m: m["type"] == "pong")
    assert mock.streams == []
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


def test_bad_audio_frame_is_reported_not_forwarded(lt):
    c, mock = lt
    host = create(c)
    ws, h, _ = connect(c, host)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(b"\x01\x02\x03")  # odd length: not 16-bit PCM
    notice, _ = until(h, lambda m: m["type"] == "notice")
    assert notice["code"] == "bad_audio"
    ws.__exit__(None, None, None)


def test_provider_failure_is_reported_to_both(lt):
    c, mock = lt
    mock.fail_with = LiveTalkError("livetalk_quota", "quota used up")
    host = create(c)
    guest = join(c, host["room_id"]).json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    err, _ = until(h, lambda m: m["type"] == "error")
    assert err["code"] == "livetalk_quota" and err["scope"] == "translation"
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


def test_stream_error_mid_conversation(lt):
    c, mock = lt
    host = create(c)
    guest = join(c, host["room_id"]).json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    until(g, lambda m: m["type"] == "audio")
    stream = mock.streams[0]
    # Deliver the provider's failure on the server's own event loop, as the real stream's reader task would.
    c.portal.call(stream.on_event, TranslationEvent("error", "service down", code="livetalk_provider_down"))
    err, _ = until(h, lambda m: m["type"] == "error")
    assert err["code"] == "livetalk_provider_down"
    state, _ = until(g, lambda m: m["type"] == "translation" and m["state"] == "failed")
    assert state["direction"] == "theirs"
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


def test_listener_language_change_restarts_the_other_stream(lt):
    c, mock = lt
    host = create(c, speak="en", listen="en")
    guest = join(c, host["room_id"], speak="kn", listen="kn").json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    until(g, lambda m: m["type"] == "audio")
    g.send_text(json.dumps({"type": "languages", "speak": "kn", "listen": "hi"}))
    until(h, lambda m: m["type"] == "peer" and m["event"] == "updated")
    h.send_bytes(SPEECH)
    until(g, lambda m: m["type"] == "audio")
    assert [s.target for s in mock.streams] == ["kn", "hi"] and mock.streams[0].closed
    g.send_text(json.dumps({"type": "languages", "speak": "kn", "listen": "or"}))
    err, _ = until(g, lambda m: m["type"] == "error")
    assert err["code"] == "unsupported_language"
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


def test_disconnect_is_shown_and_stream_closed(lt):
    c, mock = lt
    host = create(c)
    guest = join(c, host["room_id"]).json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    until(g, lambda m: m["type"] == "audio")
    h.close(1001)  # host's browser drops without saying goodbye
    msg, _ = until(g, lambda m: m["type"] == "peer" and m["event"] in ("disconnected", "left"))
    assert msg["peer"]["role"] == "host"
    assert mock.streams[0].closed
    gws.__exit__(None, None, None)


def test_reconnect_with_same_seat_replaces_old_connection(lt):
    c, _ = lt
    host = create(c)
    ws1, s1, _ = connect(c, host)
    ws2, s2, welcome = connect(c, host)
    ended, _ = until(s1, lambda m: m["type"] == "ended")
    assert ended["reason"] == "replaced" and welcome["you"]["role"] == "host"
    ws2.__exit__(None, None, None)
    ws1.__exit__(None, None, None)


def test_audio_limit(lt, monkeypatch):
    c, mock = lt
    monkeypatch.setenv("LIVETALK_MAX_AUDIO_MINUTES", "0")
    reset_livetalk_settings()
    host = create(c)
    guest = join(c, host["room_id"]).json()
    hws, h, _ = connect(c, host)
    gws, g, _ = connect(c, guest)
    h.send_text(json.dumps({"type": "mic", "on": True}))
    h.send_bytes(SPEECH)
    notice, _ = until(h, lambda m: m["type"] == "notice")
    assert notice["code"] == "audio_limit" and mock.streams == []
    hws.__exit__(None, None, None)
    gws.__exit__(None, None, None)


# ------------------------------------------------------------------ audio helpers
def test_silence_detection():
    assert audio.is_silent(b"\x00\x00" * 100)
    assert audio.is_silent((20).to_bytes(2, "little", signed=True) * 50)
    assert not audio.is_silent(SPEECH)
    assert audio.valid_input_frame(SPEECH) and not audio.valid_input_frame(b"") and not audio.valid_input_frame(b"\x00" * 3)
    assert not audio.valid_input_frame(b"\x00" * (audio.MAX_INPUT_FRAME_BYTES + 2))


# ------------------------------------------------------------------ Gemini adapter against a fake socket
class FakeGeminiSocket:
    def __init__(self, script, close_with=None):
        self.sent, self.script, self.close_with, self.closed = [], list(script), close_with, False

    async def send(self, msg):
        self.sent.append(json.loads(msg))

    async def recv(self):
        return json.dumps({"setupComplete": {}})

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.script:
            return json.dumps(self.script.pop(0))
        if self.close_with:
            raise self.close_with
        await asyncio.Event().wait()  # idle until closed (unaffected by patched sleep)

    async def close(self):
        self.closed = True


def _audio_msg(pcm):
    return {"serverContent": {"modelTurn": {"parts": [{"inlineData": {"data": base64.b64encode(pcm).decode()}}]}}}


@pytest.mark.anyio
async def test_gemini_stream_setup_events_and_silence_filter():
    sockets, events = [], []
    script = [
        {"sessionResumptionUpdate": {"newHandle": "h1", "resumable": True}},
        {"serverContent": {"inputTranscription": {"text": "Good morning", "languageCode": "en"}}},
        {"serverContent": {"outputTranscription": {"text": "ಶುಭೋದಯ", "languageCode": "kn"}}},
        _audio_msg(b"\x00\x00" * 2400),  # silence: not relayed
        _audio_msg(TRANSLATED),
    ]

    async def connect(url, **kw):
        assert "key=" not in url and kw["additional_headers"]["x-goog-api-key"] == "secret"
        sockets.append(FakeGeminiSocket(script))
        return sockets[-1]

    async def sink(ev):
        events.append(ev)

    stream = provider_mod.GeminiTranslationStream("secret", "gemini-4-live-translate", "kn", sink, 2, connect=connect)
    await stream.start()
    setup = sockets[0].sent[0]["setup"]
    assert setup["model"] == "models/gemini-4-live-translate"
    assert setup["generationConfig"]["translationConfig"] == {"targetLanguageCode": "kn", "echoTargetLanguage": False}
    await stream.send_audio(SPEECH)
    sent_audio = sockets[0].sent[1]["realtimeInput"]["audio"]
    assert sent_audio["mimeType"] == "audio/pcm;rate=16000" and base64.b64decode(sent_audio["data"]) == SPEECH
    for _ in range(20):
        await asyncio.sleep(0)
    kinds = [(e.kind, e.data if e.kind != "audio" else len(e.data)) for e in events]
    assert kinds == [("heard", "Good morning"), ("said", "ಶುಭೋದಯ"), ("audio", len(TRANSLATED))]
    assert stream._handle == "h1"
    await stream.end_audio()
    assert sockets[0].sent[-1] == {"realtimeInput": {"audioStreamEnd": True}}
    await stream.close()
    assert sockets[0].closed


class _Rcvd:
    def __init__(self, code, reason):
        self.code, self.reason = code, reason


def _closed(code, reason):
    return ConnectionClosed(_Rcvd(code, reason), None)


@pytest.mark.anyio
async def test_gemini_stream_resumes_after_drop_with_handle(monkeypatch):
    monkeypatch.setattr(provider_mod.asyncio, "sleep", _fast_sleep)
    sockets, events = [], []
    scripts = [[{"sessionResumptionUpdate": {"newHandle": "h1", "resumable": True}}], []]
    closers = [_closed(1011, "internal"), None]

    async def connect(url, **kw):
        sockets.append(FakeGeminiSocket(scripts[len(sockets)], closers[len(sockets)]))
        return sockets[-1]

    async def sink(ev):
        events.append(ev.kind)

    stream = provider_mod.GeminiTranslationStream("k", "m", "en", sink, 3, connect=connect)
    await stream.start()
    for _ in range(50):
        await _REAL_SLEEP(0)
        if "resumed" in events:
            break
    assert events[:2] == ["reconnecting", "resumed"]
    assert sockets[1].sent[0]["setup"]["sessionResumption"] == {"handle": "h1"}
    await stream.close()


@pytest.mark.anyio
async def test_gemini_policy_close_fails_without_retry(monkeypatch):
    monkeypatch.setattr(provider_mod.asyncio, "sleep", _fast_sleep)
    sockets, events = [], []

    async def connect(url, **kw):
        sockets.append(FakeGeminiSocket([], _closed(1008, "API key not valid")))
        return sockets[-1]

    async def sink(ev):
        events.append(ev)

    stream = provider_mod.GeminiTranslationStream("k", "m", "en", sink, 3, connect=connect)
    await stream.start()
    for _ in range(20):
        await _REAL_SLEEP(0)
    assert len(sockets) == 1
    assert events[-1].kind == "error" and events[-1].code == "livetalk_invalid_key"


@pytest.mark.anyio
async def test_gemini_rejected_key_at_connect():
    class Resp:
        status_code = 403

    from websockets.exceptions import InvalidStatus

    async def connect(url, **kw):
        raise InvalidStatus(Resp())

    async def sink(ev):
        pass

    stream = provider_mod.GeminiTranslationStream("k", "m", "en", sink, 3, connect=connect)
    with pytest.raises(LiveTalkError) as e:
        await stream.start()
    assert e.value.code == "livetalk_invalid_key"


_REAL_SLEEP = asyncio.sleep


async def _fast_sleep(seconds):
    await _REAL_SLEEP(0)


# ------------------------------------------------------------------ retries and model fallback (simulated failures)
class _HttpResp:
    def __init__(self, status, retry_after=None):
        self.status_code = status
        self.headers = {"Retry-After": str(retry_after)} if retry_after is not None else {}


def _http(status, retry_after=None):
    from websockets.exceptions import InvalidStatus
    return InvalidStatus(_HttpResp(status, retry_after))


class _Scripted:
    """connect() stand-in: each call takes the next outcome (an exception to raise, or a FakeGeminiSocket) and
    records which model's setup was sent."""

    def __init__(self, outcomes):
        self.outcomes, self.calls, self.sockets = list(outcomes), 0, []

    async def __call__(self, url, **kw):
        self.calls += 1
        out = self.outcomes.pop(0)
        if isinstance(out, BaseException):
            raise out
        self.sockets.append(out)
        return out

    def models(self):
        return [s.sent[0]["setup"]["model"].removeprefix("models/") for s in self.sockets]


@pytest.fixture
def sleeps(monkeypatch):
    waited = []

    async def record(seconds):
        waited.append(seconds)
        await _REAL_SLEEP(0)

    monkeypatch.setattr(provider_mod.asyncio, "sleep", record)
    return waited


async def _nop_sink(ev):
    pass


@pytest.mark.anyio
async def test_start_retries_a_temporary_failure_on_the_same_model(sleeps):
    connect = _Scripted([_http(503), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    await stream.start()
    assert connect.models() == ["main"] and stream.model == "main"
    assert len(sleeps) == 1 and 0.25 <= sleeps[0] <= 0.5  # first backoff: 0.5 s with jitter
    await stream.close()


@pytest.mark.anyio
async def test_start_falls_back_after_retries_run_out(sleeps):
    connect = _Scripted([_http(503), asyncio.TimeoutError(), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    await stream.start()
    assert connect.calls == 3  # main twice (START_ATTEMPTS_PER_MODEL), then backup
    assert connect.models() == ["backup"] and stream.model == "backup"
    await stream.close()


@pytest.mark.anyio
async def test_missing_model_goes_straight_to_the_fallback(sleeps):
    connect = _Scripted([_http(404), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    await stream.start()
    assert connect.calls == 2 and connect.models() == ["backup"] and sleeps == []
    await stream.close()


@pytest.mark.anyio
@pytest.mark.parametrize("status", [401, 403])
async def test_rejected_key_is_not_retried_or_tried_on_other_models(sleeps, status):
    connect = _Scripted([_http(status), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    with pytest.raises(LiveTalkError) as e:
        await stream.start()
    assert e.value.code == "livetalk_invalid_key" and connect.calls == 1 and sleeps == []


@pytest.mark.anyio
async def test_retry_after_is_honoured(sleeps):
    connect = _Scripted([_http(429, retry_after=2), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    await stream.start()
    assert sleeps == [2.0] and connect.models() == ["main"]
    await stream.close()


@pytest.mark.anyio
async def test_long_retry_after_moves_to_the_next_model_without_waiting(sleeps):
    connect = _Scripted([_http(429, retry_after=60), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    await stream.start()
    assert sleeps == [] and connect.models() == ["backup"]
    await stream.close()


@pytest.mark.anyio
async def test_every_model_failing_reports_the_last_error(sleeps):
    connect = _Scripted([_http(503), _http(503), _http(429), _http(429)])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", _nop_sink, 3, connect=connect)
    with pytest.raises(LiveTalkError) as e:
        await stream.start()
    assert e.value.code == "livetalk_quota" and connect.calls == 4


@pytest.mark.anyio
async def test_dropped_stream_falls_back_to_a_fresh_session_on_the_next_model(sleeps):
    events = []

    async def sink(ev):
        events.append(ev.kind)

    first = FakeGeminiSocket([{"sessionResumptionUpdate": {"newHandle": "h1", "resumable": True}}], _closed(1011, "x"))
    # main drops; reconnecting to main fails 3 times (max_reconnects); backup takes over
    connect = _Scripted([first, _http(503), _http(502), OSError("down"), FakeGeminiSocket([])])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", sink, 3, connect=connect)
    await stream.start()
    await stream.send_audio(SPEECH)
    for _ in range(100):
        await _REAL_SLEEP(0)
        if "resumed" in events:
            break
    assert events == ["reconnecting", "resumed"]
    assert connect.calls == 5 and connect.models() == ["main", "backup"] and stream.model == "backup"
    # the handle belonged to main's session, so backup starts a new one
    assert connect.sockets[1].sent[0]["setup"]["sessionResumption"] == {}
    assert len(sleeps) == 2 and all(0 < s <= 1.0 for s in sleeps)  # backoff between main's 3 attempts
    await stream.close()


@pytest.mark.anyio
async def test_dropped_stream_reports_failure_when_no_model_answers(sleeps):
    events = []

    async def sink(ev):
        events.append(ev)

    connect = _Scripted([FakeGeminiSocket([], _closed(1011, "x")), _http(503), _http(503), _http(503), _http(404)])
    stream = provider_mod.GeminiTranslationStream("k", ["main", "backup"], "en", sink, 3, connect=connect)
    await stream.start()
    for _ in range(100):
        await _REAL_SLEEP(0)
        if events and events[-1].kind == "error":
            break
    assert [e.kind for e in events] == ["reconnecting", "error"]
    assert events[-1].code == "livetalk_model_not_found" and connect.calls == 5
    await stream.send_audio(SPEECH)  # ignored once the stream has failed
    assert connect.calls == 5


def test_backoff_grows_with_jitter_and_is_capped():
    for attempt, cap in [(0, 0.5), (1, 1.0), (2, 2.0), (3, 4.0), (8, 4.0)]:
        values = [provider_mod.backoff_delay(attempt) for _ in range(200)]
        assert all(cap / 2 <= v <= cap for v in values) and len(set(values)) > 1
    assert provider_mod.backoff_delay(5, retry_after=1.5) == 1.5


def test_model_list_comes_from_settings(monkeypatch):
    from app.livetalk.config import LiveTalkSettings
    monkeypatch.setenv("LIVETALK_MODEL", "main")
    monkeypatch.setenv("LIVETALK_FALLBACK_MODELS", " backup , main,other ")
    assert LiveTalkSettings().models == ("main", "backup", "other")
    monkeypatch.setenv("LIVETALK_FALLBACK_MODELS", "")
    assert LiveTalkSettings().models == ("main",)


def test_livetalk_is_registered_in_unified_server():
    """The unified server serves LiveTalk next to the existing APIs, which still answer as before."""
    import subprocess
    import sys
    from pathlib import Path

    code = r"""
from fastapi.testclient import TestClient
from app.unified_main import app
c = TestClient(app)
assert c.get("/api/livetalk/config").status_code == 200
assert c.get("/api/translation/capabilities").status_code == 200
assert c.get("/api/stem/catalogue").status_code == 200
assert c.get("/api/health").status_code == 200
assert c.post("/api/livetalk/rooms", json={"speak": "en", "listen": "kn"}).status_code == 403  # app header required
print("ok")
"""
    res = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1], capture_output=True,
                         text=True, timeout=120)
    assert res.returncode == 0 and res.stdout.strip().endswith("ok"), res.stderr[-2000:]


def test_captions_pair_phrases_by_order(lt, monkeypatch):
    """Original and translation are split into phrases separately and paired by order, so a translation that
    arrives after the next phrase has started still lands next to its own original."""
    from app.livetalk import service
    c, _ = lt
    clock = [100.0]
    monkeypatch.setattr(service.time, "monotonic", lambda: clock[0])
    conn = service.Connection.__new__(service.Connection)
    conn.last_caption, conn.segment = {"heard": 0.0, "said": 0.0}, {"heard": 0, "said": 0}
    sent = []

    async def send_json(msg):
        sent.append(msg)

    conn.send_json, conn.peer = send_json, lambda: None

    def ev(kind, at):
        clock[0] = at
        c.portal.call(conn._on_event, TranslationEvent(kind, f"{kind}@{at}"))

    ev("heard", 100.0)   # phrase 1 starts
    ev("heard", 100.5)
    ev("said", 101.0)    # translation of phrase 1
    ev("said", 102.0)
    ev("heard", 103.0)   # phrase 2 starts (pause in the original)
    ev("said", 102.9 + 0.2)  # late end of translation 1: no pause in the translation yet, so still phrase 1
    ev("said", 105.0)    # pause in the translation: translation of phrase 2
    ev("said", 107.0)    # another pause cannot run ahead of what was heard: still phrase 2
    assert [(m["kind"], m["segment"]) for m in sent] == [
        ("heard", 1), ("heard", 1), ("said", 1), ("said", 1), ("heard", 2), ("said", 1), ("said", 2), ("said", 2)]


def test_provider_close_reasons_map_to_the_right_error():
    m = provider_mod._error_for_close
    google_404 = ("models/x is not found for API version v1beta, or is not supported for bidiGenerateContent. C")
    assert m(1008, google_404).code == "livetalk_model_not_found"
    assert m(1008, "API key not valid. Please pass a valid API key.").code == "livetalk_invalid_key"
    assert m(1011, "You exceeded your current quota").code == "livetalk_quota"
    assert m(1011, "Rate limit reached").code == "livetalk_quota"
    assert m(1011, "Internal error encountered.").code == "livetalk_provider_down"
