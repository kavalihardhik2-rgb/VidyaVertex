"""Speech-translation provider adapters for LiveTalk.

The rest of LiveTalk only uses SpeechTranslationProvider.open_stream() and the TranslationStream methods, so another
real-time speech-translation service can be added here without changing the room logic or the frontend.

One stream translates ONE person's microphone into ONE target language. A two-person conversation uses two
independent streams, one per direction.

Gemini Live Translate (default): a WebSocket to Google's Live API with a dedicated translation model. It hears
16 kHz PCM, detects the spoken language itself, and streams back translated speech (24 kHz PCM) plus captions of
what was heard and what was said. The API key is sent in a request header, never in a URL, and is never logged.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import random
from collections import deque
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Protocol, Sequence

import websockets
from websockets.exceptions import ConnectionClosed, InvalidStatus

from . import audio
from .config import get_livetalk_settings

log = logging.getLogger("vidya.livetalk")

GEMINI_LIVE_URL = ("wss://generativelanguage.googleapis.com/ws/"
                   "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent")


class LiveTalkError(Exception):
    """An error the person in the room should be told about, with a stable code for the frontend."""

    def __init__(self, code: str, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = retry_after  # seconds the provider asked us to wait (Retry-After), if any


# Failures worth trying again on the same model: network trouble, timeouts, overload, rate limits.
RETRYABLE = frozenset({"livetalk_unreachable", "livetalk_timeout", "livetalk_provider_down", "livetalk_quota"})
# A bad key fails the same way on every model, so nothing else is tried. Any other failure moves on to the next model.
STOP_ALL = frozenset({"livetalk_invalid_key"})
MAX_RETRY_AFTER = 8.0  # a longer requested wait is not worth it mid-conversation: try the next model instead


def backoff_delay(attempt: int, retry_after: Optional[float] = None) -> float:
    """Seconds to wait before retry number `attempt` (0-based): the provider's Retry-After when it sent one,
    otherwise exponential backoff (0.5, 1, 2, 4 s cap) with jitter so two streams do not retry in step."""
    if retry_after is not None:
        return max(0.0, retry_after)
    return min(4.0, 0.5 * 2 ** attempt) * random.uniform(0.5, 1.0)


def _retry_after(headers) -> Optional[float]:
    try:
        value = headers.get("Retry-After") if headers is not None else None
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None  # an HTTP date or junk: fall back to normal backoff


@dataclass
class TranslationEvent:
    # audio: translated speech (bytes, 24 kHz PCM16) | heard: caption of the original speech |
    # said: caption of the translation | error: the stream failed for good (code + message) |
    # reconnecting / resumed: brief provider interruption, handled automatically
    kind: str
    data: bytes | str | None = None
    language: str | None = None
    code: str | None = None


EventSink = Callable[[TranslationEvent], Awaitable[None]]


class TranslationStream(Protocol):
    async def send_audio(self, pcm16_16k: bytes) -> None: ...
    async def end_audio(self) -> None: ...
    async def close(self) -> None: ...


class SpeechTranslationProvider(Protocol):
    name: str
    model: str

    async def open_stream(self, *, target_language: str, on_event: EventSink) -> TranslationStream: ...


# --------------------------------------------------------------------------------------------- Gemini Live Translate
def _setup_message(model: str, target: str, handle: Optional[str]) -> str:
    return json.dumps({"setup": {
        "model": f"models/{model}",
        "inputAudioTranscription": {},
        "outputAudioTranscription": {},
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            # echoTargetLanguage false: speech already in the listener's language is not repeated. This also stops
            # translated audio that leaks back into a microphone from being translated again.
            "translationConfig": {"targetLanguageCode": target, "echoTargetLanguage": False},
        },
        # Lets a dropped connection continue the same translation session.
        "sessionResumption": {"handle": handle} if handle else {},
    }})


def _error_for_status(status: int) -> LiveTalkError:
    if status in (401, 403):
        return LiveTalkError("livetalk_invalid_key", "The speech translation service rejected the server's API key.")
    if status == 404:
        return LiveTalkError("livetalk_model_not_found", "The configured speech translation model was not found.")
    if status == 429:
        return LiveTalkError("livetalk_quota", "The speech translation quota is used up. Try again later.")
    return LiveTalkError("livetalk_provider_down", "The speech translation service is not available right now.")


def _error_for_close(code: Optional[int], reason: str) -> LiveTalkError:
    text = (reason or "").lower()
    if "api key" in text or "permission" in text or "unauthenticated" in text:
        return _error_for_status(403)
    # Checked before quota: Google's "model not found" text names bidiGenerateContent, which contains "rate".
    if "not found" in text or "not supported" in text:
        return _error_for_status(404)
    if "quota" in text or "resource has been exhausted" in text or "rate limit" in text or "too many" in text:
        return _error_for_status(429)
    return _error_for_status(503)


class GeminiTranslationStream:
    SETUP_TIMEOUT = 15.0
    MAX_BUFFERED_FRAMES = 30  # about 3 s of microphone audio is kept while the provider reconnects
    START_ATTEMPTS_PER_MODEL = 2  # when a stream first opens, keep the wait short: retry once, then the next model

    def __init__(self, api_key: str, model: str | Sequence[str], target: str, on_event: EventSink,
                 max_reconnects: int, url: str = GEMINI_LIVE_URL, connect=None):
        # model: one model name, or the preferred model followed by fallbacks.
        models = [model] if isinstance(model, str) else list(model)
        self._models = list(dict.fromkeys(m for m in models if m)) or ["gemini-4-live-translate"]
        self._current = 0  # index into self._models of the model in use
        self._key, self._target, self._on_event = api_key, target, on_event
        self._max_reconnects, self._url = max(1, max_reconnects), url
        self._connect = connect or websockets.connect
        self._ws = None
        self._handle: Optional[str] = None
        self._buffer: deque[bytes] = deque(maxlen=self.MAX_BUFFERED_FRAMES)
        self._ready = asyncio.Event()
        self._closing = False
        self._reader: Optional[asyncio.Task] = None

    @property
    def model(self) -> str:
        return self._models[self._current]

    async def _open(self, model: str) -> None:
        try:
            ws = await asyncio.wait_for(
                self._connect(self._url, additional_headers={"x-goog-api-key": self._key}, max_size=4 * 1024 * 1024,
                              open_timeout=self.SETUP_TIMEOUT, ping_interval=20, ping_timeout=20),
                self.SETUP_TIMEOUT)
        except InvalidStatus as exc:
            err = _error_for_status(exc.response.status_code)
            err.retry_after = _retry_after(getattr(exc.response, "headers", None))
            raise err from exc
        except (OSError, asyncio.TimeoutError) as exc:
            raise LiveTalkError("livetalk_unreachable", "Could not reach the speech translation service.") from exc
        try:
            await ws.send(_setup_message(model, self._target, self._handle))
            while True:
                first = json.loads(await asyncio.wait_for(ws.recv(), self.SETUP_TIMEOUT))
                if "setupComplete" in first:
                    break
        except ConnectionClosed as exc:
            raise _error_for_close(exc.rcvd.code if exc.rcvd else None, exc.rcvd.reason if exc.rcvd else "") from exc
        except asyncio.TimeoutError as exc:
            await ws.close()
            raise LiveTalkError("livetalk_timeout", "The speech translation service did not answer in time.") from exc
        self._ws = ws

    async def _connect_with_fallback(self, attempts_per_model: int) -> None:
        """Open a provider connection: the current model first, with retries for temporary failures, then each
        fallback model in order. Raises the last LiveTalkError when none of them can be reached."""
        order = [self._current] + [i for i in range(len(self._models)) if i != self._current]
        last: Optional[LiveTalkError] = None
        for n, index in enumerate(order):
            model = self._models[index]
            if index != self._current:
                self._handle = None  # a resumption handle belongs to one model's session
            for attempt in range(attempts_per_model):
                if self._closing:
                    raise LiveTalkError("livetalk_closed", "The translation stream was closed.")
                if attempt:
                    delay = backoff_delay(attempt - 1, last.retry_after if last else None)
                    if delay > MAX_RETRY_AFTER:
                        log.warning("Translation model %s asked to wait %.0f s; trying the next model", model, delay)
                        break
                    await asyncio.sleep(delay)
                try:
                    await self._open(model)
                except LiveTalkError as exc:
                    last = exc
                    log.warning("Translation model %s: attempt %d of %d failed (%s)", model, attempt + 1,
                                attempts_per_model, exc.code)
                    if exc.code not in RETRYABLE:
                        break
                    continue
                if n:
                    log.warning("Translation fell back to model %s", model)
                self._current = index
                log.info("Translation stream connected (model %s, target %s)", model, self._target)
                return
            if last is not None and last.code in STOP_ALL:
                break
            if n + 1 < len(order):
                log.warning("Translation model %s unavailable (%s); falling back to %s", model,
                            last.code if last else "unknown", self._models[order[n + 1]])
        raise last or _error_for_status(503)

    async def start(self) -> None:
        await self._connect_with_fallback(self.START_ATTEMPTS_PER_MODEL)
        self._ready.set()
        self._reader = asyncio.create_task(self._read_forever())

    async def _handle_message(self, msg: dict) -> bool:
        """Returns True when the server asked us to move to a new connection (goAway)."""
        update = msg.get("sessionResumptionUpdate")
        if update and update.get("resumable") and update.get("newHandle"):
            self._handle = update["newHandle"]
        content = msg.get("serverContent") or {}
        for part in (content.get("modelTurn") or {}).get("parts", []):
            data = (part.get("inlineData") or {}).get("data")
            if data:
                pcm = base64.b64decode(data)
                if not audio.is_silent(pcm):
                    await self._on_event(TranslationEvent("audio", pcm))
        for key, kind in (("inputTranscription", "heard"), ("outputTranscription", "said")):
            tr = content.get(key)
            if tr and tr.get("text"):
                await self._on_event(TranslationEvent(kind, tr["text"], language=tr.get("languageCode")))
        return "goAway" in msg

    async def _read_forever(self) -> None:
        while not self._closing:
            ws, failure = self._ws, None
            try:
                async for raw in ws:
                    if await self._handle_message(json.loads(raw)):
                        log.info("Translation provider asked to reconnect (goAway)")
                        break
            except ConnectionClosed as exc:
                failure = exc
            except (ValueError, TypeError):
                log.warning("Unreadable message from the translation provider; reconnecting")
            if self._closing:
                return
            if failure is not None and failure.rcvd is not None and failure.rcvd.code == 1008:
                error = _error_for_close(failure.rcvd.code, failure.rcvd.reason)
                if error.code in STOP_ALL:
                    # A rejected key fails the same way on every model and every retry.
                    await self._fail(error)
                    return
            await self._close_ws(ws)
            if not await self._reconnect():
                return

    async def _reconnect(self) -> bool:
        self._ready.clear()
        await self._on_event(TranslationEvent("reconnecting"))
        try:
            await self._connect_with_fallback(self._max_reconnects)
        except LiveTalkError as exc:
            if not self._closing:
                await self._fail(exc)
            return False
        if self._closing:
            await self._close_ws(self._ws)
            return False
        self._ready.set()
        while self._buffer:
            await self._send_frame(self._buffer.popleft())
        await self._on_event(TranslationEvent("resumed"))
        return True

    async def _fail(self, error: LiveTalkError) -> None:
        self._closing = True
        await self._on_event(TranslationEvent("error", error.message, code=error.code))

    async def _send_frame(self, pcm: bytes) -> None:
        msg = {"realtimeInput": {"audio": {"data": base64.b64encode(pcm).decode("ascii"), "mimeType": audio.INPUT_MIME}}}
        await self._ws.send(json.dumps(msg))

    async def send_audio(self, pcm16_16k: bytes) -> None:
        if self._closing:
            return
        if not self._ready.is_set():
            self._buffer.append(pcm16_16k)
            return
        try:
            await self._send_frame(pcm16_16k)
        except ConnectionClosed:
            self._buffer.append(pcm16_16k)  # the reader task notices the closed socket and reconnects

    async def end_audio(self) -> None:
        if self._ready.is_set() and not self._closing:
            try:
                await self._ws.send(json.dumps({"realtimeInput": {"audioStreamEnd": True}}))
            except ConnectionClosed:
                pass

    @staticmethod
    async def _close_ws(ws) -> None:
        try:
            await ws.close()
        except Exception:  # already closed
            pass

    async def close(self) -> None:
        self._closing = True
        self._ready.clear()
        if self._reader and self._reader is not asyncio.current_task():
            self._reader.cancel()
        if self._ws is not None:
            await self._close_ws(self._ws)


class GeminiLiveTranslateProvider:
    name = "gemini"

    def __init__(self, api_key: str, models: str | Sequence[str], max_reconnects: int):
        self._key, self._max_reconnects = api_key, max_reconnects
        self.models = [models] if isinstance(models, str) else list(models)
        self.model = self.models[0]  # the preferred model; the others are fallbacks

    async def open_stream(self, *, target_language: str, on_event: EventSink) -> GeminiTranslationStream:
        stream = GeminiTranslationStream(self._key, self.models, target_language, on_event, self._max_reconnects)
        await stream.start()
        return stream


# --------------------------------------------------------------------------------------------- selection
_override: Optional[SpeechTranslationProvider] = None


def set_speech_provider_override(provider: Optional[SpeechTranslationProvider]) -> None:
    """Tests only: replace the real provider with a test double."""
    global _override
    _override = provider


def get_speech_provider() -> Optional[SpeechTranslationProvider]:
    if _override is not None:
        return _override
    s = get_livetalk_settings()
    if s.provider == "gemini" and s.configured:
        return GeminiLiveTranslateProvider(s.api_key, s.models, s.max_provider_reconnects)
    return None
