"""One LiveTalk WebSocket connection: authenticates a seat, runs that person's translation stream and relays its
output to the other person.

Direction of each stream: person A's microphone -> translated into B's listening language -> played to B.
Person B has a separate stream the other way. The two never share audio, so both can talk at once.

Captions of both directions go to both people, tagged "me" or "peer", so each screen shows the whole conversation.
Captions and audio are only relayed in memory; nothing is stored or logged.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from . import audio
from .config import get_livetalk_settings
from .languages import is_offered, provider_code
from .provider import LiveTalkError, TranslationEvent, get_speech_provider
from .room_manager import Participant, Room, rooms

log = logging.getLogger("vidya.livetalk")

HELLO_TIMEOUT = 10.0
# A pause longer than this starts a new caption line. The original and the translation are split into phrases
# separately (the translation runs a second or so behind) and paired by order: phrase n of the original goes with
# phrase n of the translation.
CAPTION_GAP_SECONDS = 1.2
# After a failed attempt to open a translation stream, wait this long before trying again on new audio.
STREAM_RETRY_SECONDS = 5.0
NOTICE_INTERVAL = 3.0

# WebSocket close codes (4000-4999 are free for applications).
CLOSE_AUTH = 4401
CLOSE_NOT_FOUND = 4404
CLOSE_REPLACED = 4409
CLOSE_ENDED = 4000

_background: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


class Connection:
    def __init__(self, ws: WebSocket, room: Room, participant: Participant):
        self.ws, self.room, self.p = ws, room, participant
        self.open = True
        self._send_lock = asyncio.Lock()
        self._stream_lock = asyncio.Lock()
        self.stream = None
        self.stream_target: Optional[str] = None
        self.stream_retry_at = 0.0
        self.last_audio = 0.0
        self.last_caption = {"heard": 0.0, "said": 0.0}
        self.segment = {"heard": 0, "said": 0}
        self.mic_on = False
        self._notices: dict[str, float] = {}
        self.ended = False

    # ------------------------------------------------------------------ sending
    async def send_json(self, msg: dict) -> None:
        if not self.open:
            return
        try:
            async with self._send_lock:
                await self.ws.send_text(json.dumps(msg, ensure_ascii=False))
        except Exception:  # the browser went away; the receive loop will clean up
            self.open = False

    async def send_bytes(self, data: bytes) -> None:
        if not self.open:
            return
        try:
            async with self._send_lock:
                await self.ws.send_bytes(data)
        except Exception:
            self.open = False

    async def notice(self, code: str, message: str) -> None:
        """A status message sent at most every few seconds, for things that repeat with every audio frame."""
        now = time.monotonic()
        if now - self._notices.get(code, 0) >= NOTICE_INTERVAL:
            self._notices[code] = now
            await self.send_json({"type": "notice", "code": code, "message": message})

    def peer(self) -> Optional[Participant]:
        return self.room.peer_of(self.p.id)

    async def to_peer_json(self, msg: dict) -> None:
        peer = self.peer()
        if peer and peer.connection is not None:
            await peer.connection.send_json(msg)

    # ------------------------------------------------------------------ translation stream (this person's voice)
    async def _on_event(self, ev: TranslationEvent) -> None:
        peer = self.peer()
        peer_conn = peer.connection if peer else None
        if ev.kind == "audio":
            if peer_conn is not None:
                await peer_conn.send_bytes(ev.data)
            return
        if ev.kind in ("heard", "said"):
            now = time.monotonic()
            if now - self.last_caption[ev.kind] > CAPTION_GAP_SECONDS:
                self.segment[ev.kind] += 1
            self.last_caption[ev.kind] = now
            segment = self.segment[ev.kind]
            if ev.kind == "said":  # a translation cannot be ahead of what was heard
                segment = self.segment["said"] = min(segment, max(self.segment["heard"], 1))
            base = {"type": "caption", "kind": ev.kind, "text": ev.data, "lang": ev.language, "segment": segment}
            await self.send_json({**base, "who": "me"})
            if peer_conn is not None:
                await peer_conn.send_json({**base, "who": "peer"})
            return
        if ev.kind in ("reconnecting", "resumed"):
            state = "reconnecting" if ev.kind == "reconnecting" else "translating"
            await self.send_json({"type": "translation", "direction": "mine", "state": state})
            await self.to_peer_json({"type": "translation", "direction": "theirs", "state": state})
            return
        if ev.kind == "error":
            log.warning("LiveTalk translation stream failed (%s)", ev.code)
            self.stream, self.stream_target = None, None
            self.stream_retry_at = time.monotonic() + STREAM_RETRY_SECONDS
            await self.send_json({"type": "error", "code": ev.code, "message": ev.data, "scope": "translation"})
            await self.to_peer_json({"type": "translation", "direction": "theirs", "state": "failed"})

    async def close_stream(self) -> None:
        async with self._stream_lock:
            stream, self.stream, self.stream_target = self.stream, None, None
        if stream is not None:
            await stream.close()
            await self.send_json({"type": "translation", "direction": "mine", "state": "idle"})
            await self.to_peer_json({"type": "translation", "direction": "theirs", "state": "idle"})

    async def _ensure_stream(self, target: str):
        async with self._stream_lock:
            if self.stream is not None and self.stream_target == target:
                return self.stream
            if self.stream is not None:  # the listener changed language
                old, self.stream = self.stream, None
                await old.close()
            if time.monotonic() < self.stream_retry_at:
                return None
            provider = get_speech_provider()
            if provider is None:
                self.stream_retry_at = time.monotonic() + STREAM_RETRY_SECONDS
                await self.send_json({"type": "error", "code": "livetalk_not_configured", "scope": "translation",
                                      "message": "Speech translation is not set up on this server. Add GEMINI_API_KEY "
                                                 "(or LIVETALK_API_KEY) to backend/.env and restart it."})
                return None
            await self.send_json({"type": "translation", "direction": "mine", "state": "connecting"})
            try:
                self.stream = await provider.open_stream(target_language=target, on_event=self._on_event)
            except LiveTalkError as exc:
                log.warning("Could not open a LiveTalk translation stream (%s)", exc.code)
                self.stream_retry_at = time.monotonic() + STREAM_RETRY_SECONDS
                await self.send_json({"type": "error", "code": exc.code, "message": exc.message, "scope": "translation"})
                await self.send_json({"type": "translation", "direction": "mine", "state": "failed"})
                return None
            self.stream_target = target
            await self.send_json({"type": "translation", "direction": "mine", "state": "translating"})
            await self.to_peer_json({"type": "translation", "direction": "theirs", "state": "translating"})
            return self.stream

    async def prewarm(self) -> None:
        """Open the translation stream as soon as the microphone is switched on (and the other person is here),
        so the first words are not delayed by connecting to the provider."""
        peer = self.peer()
        s = get_livetalk_settings()
        if (self.open and self.mic_on and peer is not None and peer.connection is not None
                and self.p.audio_seconds < s.max_audio_minutes_per_person * 60):
            self.last_audio = time.monotonic()
            await self._ensure_stream(provider_code(peer.listen))

    async def handle_audio(self, frame: bytes) -> None:
        if not audio.valid_input_frame(frame):
            await self.notice("bad_audio", "Some microphone audio could not be read and was skipped.")
            return
        if not self.mic_on:
            return
        peer = self.peer()
        if peer is None or peer.connection is None:
            await self.notice("waiting_for_peer", "Waiting for the other person to connect. Your speech will be "
                                                  "translated once they are here.")
            if self.stream is not None:
                await self.close_stream()
            return
        s = get_livetalk_settings()
        self.p.audio_seconds += audio.input_seconds(frame)
        if self.p.audio_seconds > s.max_audio_minutes_per_person * 60:
            await self.notice("audio_limit", f"You have used this conversation's {s.max_audio_minutes_per_person}-minute "
                                             "speaking limit. Start a new conversation to continue.")
            if self.stream is not None:
                await self.close_stream()
            return
        self.last_audio = time.monotonic()
        stream = await self._ensure_stream(provider_code(peer.listen))
        if stream is not None:
            await stream.send_audio(frame)

    # ------------------------------------------------------------------ control messages
    async def handle_control(self, msg: dict) -> bool:
        """Returns False when the connection should end."""
        kind = msg.get("type")
        if kind == "ping":
            await self.send_json({"type": "pong"})
        elif kind == "mic":
            self.mic_on = bool(msg.get("on"))
            if self.mic_on:
                _spawn(self.prewarm())
            else:
                if self.stream is not None:
                    await self.stream.end_audio()
                await self.to_peer_json({"type": "peer_speaking", "on": False})
        elif kind == "speaking":
            await self.to_peer_json({"type": "peer_speaking", "on": bool(msg.get("on"))})
        elif kind == "languages":
            speak, listen = str(msg.get("speak", "")).lower(), str(msg.get("listen", "")).lower()
            if not (is_offered(speak) and is_offered(listen)):
                await self.send_json({"type": "error", "code": "unsupported_language", "scope": "room",
                                      "message": "LiveTalk does not support that language yet."})
                return True
            listen_changed = listen != self.p.listen
            self.p.speak, self.p.listen = speak, listen
            await self.send_json({"type": "you", "you": self.p.public()})
            await self.to_peer_json({"type": "peer", "event": "updated", "peer": self.p.public()})
            peer = self.peer()
            if listen_changed and peer and peer.connection is not None and peer.connection.stream is not None:
                await peer.connection.close_stream()  # reopens in the new language with their next audio
        elif kind == "end":
            self.ended = True
            return False
        return True

    # ------------------------------------------------------------------ housekeeping
    async def ticker(self) -> None:
        s = get_livetalk_settings()
        while self.open:
            await asyncio.sleep(2)
            now = time.monotonic()
            if self.stream is not None and now - self.last_audio > s.stream_idle_seconds:
                await self.close_stream()
            if self.room.started is not None and now - self.room.started > s.max_session_minutes * 60:
                await self.send_json({"type": "ended", "reason": "time_limit",
                                      "message": f"This conversation reached its {s.max_session_minutes}-minute limit."})
                self.ended = True
                self.room.closed = True
                await self.ws.close(CLOSE_ENDED)
                return


async def _hello(ws: WebSocket, room_id: str) -> tuple[Room, Participant]:
    try:
        raw = await asyncio.wait_for(ws.receive_text(), HELLO_TIMEOUT)
        msg = json.loads(raw)
    except (asyncio.TimeoutError, ValueError, KeyError):
        raise LiveTalkError("not_in_room", "The connection did not identify itself. Join the conversation again.")
    if not isinstance(msg, dict) or msg.get("type") != "hello":
        raise LiveTalkError("not_in_room", "The connection did not identify itself. Join the conversation again.")
    return rooms.authenticate(room_id, str(msg.get("token", "")))


async def _after_disconnect(room: Room, p: Participant) -> None:
    """Keep the seat for a short while so a dropped browser can reconnect; then tell the other person."""
    await asyncio.sleep(get_livetalk_settings().reconnect_grace_seconds)
    if p.connection is None and p.id in room.participants:
        rooms.leave(room, p.id)
        peer = room.peer_of(p.id)
        if peer and peer.connection is not None:
            await peer.connection.send_json({"type": "peer", "event": "left", "peer": p.public()})


async def serve(ws: WebSocket, room_id: str) -> None:
    await ws.accept()
    try:
        room, p = await _hello(ws, room_id)
    except LiveTalkError as exc:
        await ws.send_text(json.dumps({"type": "error", "code": exc.code, "message": exc.message, "scope": "room"}))
        await ws.close(CLOSE_NOT_FOUND if exc.code == "room_not_found" else CLOSE_AUTH)
        return
    except WebSocketDisconnect:
        return

    old = p.connection
    if old is not None:  # the same seat opened in a new tab or after a network change: keep only the newest
        await old.send_json({"type": "ended", "reason": "replaced",
                             "message": "This conversation was opened in another window."})
        old.open = False
        await old.close_stream()
        try:
            await old.ws.close(CLOSE_REPLACED)
        except Exception:
            pass

    conn = Connection(ws, room, p)
    p.connection, p.left_at = conn, None
    room.last_active = time.monotonic()
    if room.connected_count() == 2 and room.started is None:
        room.started = time.monotonic()
    s = get_livetalk_settings()
    peer = room.peer_of(p.id)
    provider = get_speech_provider()
    await conn.send_json({
        "type": "welcome", "room_id": room.id, "you": p.public(), "peer": peer.public() if peer else None,
        "limits": {"max_session_minutes": s.max_session_minutes, "max_audio_minutes": s.max_audio_minutes_per_person},
        "provider": {"name": provider.name, "model": provider.model} if provider else None,
    })
    await conn.to_peer_json({"type": "peer", "event": "connected", "peer": p.public()})
    if peer is not None and peer.connection is not None and peer.connection.mic_on:
        _spawn(peer.connection.prewarm())  # they were already talking: get their translation ready for us
    ticker = asyncio.create_task(conn.ticker())
    try:
        while conn.open:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                await conn.handle_audio(msg["bytes"])
            elif msg.get("text") is not None:
                try:
                    control = json.loads(msg["text"])
                except ValueError:
                    continue
                if isinstance(control, dict) and not await conn.handle_control(control):
                    break
    except WebSocketDisconnect:
        pass
    except RuntimeError:  # receive after the socket closed
        pass
    finally:
        conn.open = False
        ticker.cancel()
        await conn.close_stream()
        if p.connection is conn:
            p.connection = None
            p.left_at = time.monotonic()
            room.last_active = time.monotonic()
            peer = room.peer_of(p.id)
            if conn.ended:
                rooms.leave(room, p.id)
                if peer and peer.connection is not None and not room.closed:
                    await peer.connection.send_json({"type": "peer", "event": "left", "peer": p.public()})
            else:
                if peer and peer.connection is not None:
                    await peer.connection.send_json({"type": "peer", "event": "disconnected", "peer": p.public()})
                _spawn(_after_disconnect(room, p))
        try:
            await ws.close()
        except Exception:
            pass
