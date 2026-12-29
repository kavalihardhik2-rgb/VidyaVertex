"""LiveTalk endpoints: real-time two-way speech translation between two people.

HTTP
  GET  /api/livetalk/config               languages offered, limits, whether speech translation is set up
  POST /api/livetalk/rooms                create a room; returns its code and the creator's seat token
  POST /api/livetalk/rooms/{room_id}/join take the second seat; returns a seat token

WebSocket  /api/livetalk/ws/{room_id}
  First message from the browser (within 10 s): {"type": "hello", "token": "<seat token>"}
  Browser -> server
    binary frames: microphone audio, PCM 16-bit little-endian mono 16 kHz, about 100 ms each
    {"type": "mic", "on": true|false}          microphone started or paused
    {"type": "speaking", "on": true|false}     local voice activity, shown to the other person
    {"type": "languages", "speak": "en", "listen": "kn"}
    {"type": "ping"}  |  {"type": "end"}
  Server -> browser
    binary frames: translated speech for this person, PCM 16-bit little-endian mono 24 kHz
    welcome, you, peer (connected|disconnected|left|updated), peer_speaking,
    caption {who: me|peer, kind: heard|said, text, lang, segment},
    translation {direction: mine|theirs, state: connecting|translating|reconnecting|idle|failed},
    notice {code, message}, error {code, message, scope}, ended {reason, message}, pong

Seat tokens travel in request bodies and the first WebSocket message, never in URLs, so they do not appear in logs.
Logged-in accounts are used when present; set LIVETALK_REQUIRE_LOGIN=1 to allow only logged-in users.
"""
from __future__ import annotations

from fastapi import APIRouter, Request, WebSocket

from app.routes.accounts import _csrf, current_user
from vidya_shared.errors import AppError

from . import service
from .config import get_livetalk_settings
from .languages import is_offered, offered_languages, unsupported_languages
from .provider import LiveTalkError, get_speech_provider
from .room_manager import MAX_PARTICIPANTS, rooms
from .schemas import ParticipantRequest, SeatResponse

router = APIRouter(prefix="/api/livetalk", tags=["livetalk"])

_STATUS = {"rate_limited": 429, "server_busy": 503, "too_many_rooms": 429, "room_not_found": 404, "room_full": 409,
           "not_in_room": 403, "unsupported_language": 422, "livetalk_not_configured": 503, "not_logged_in": 401}


def _app_error(exc: LiveTalkError) -> AppError:
    return AppError(exc.code, exc.message, _STATUS.get(exc.code, 400))


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _check(req: ParticipantRequest, request: Request):
    _csrf(request)
    s = get_livetalk_settings()
    user = current_user(request)
    if s.require_login and not user:
        raise AppError("not_logged_in", "Please log in to use LiveTalk.", 401)
    if get_speech_provider() is None:
        raise AppError("livetalk_not_configured", "Speech translation is not set up on this server. Add GEMINI_API_KEY "
                                                  "(or LIVETALK_API_KEY) to backend/.env and restart it.", 503)
    for code in (req.speak, req.listen):
        if not is_offered(code):
            raise AppError("unsupported_language", f"LiveTalk does not support the language '{code}' yet.", 422,
                           {"offered": [lang["code"] for lang in offered_languages()]})
    try:
        rooms.check_rate(_client(request))
    except LiveTalkError as exc:
        raise _app_error(exc)
    return user


def _seat(room, p, token) -> SeatResponse:
    s = get_livetalk_settings()
    return SeatResponse(room_id=room.id, participant_id=p.id, token=token, role=p.role,
                        expires_in_seconds=s.idle_room_minutes * 60, max_session_minutes=s.max_session_minutes)


@router.get("/config")
def config():
    s = get_livetalk_settings()
    provider = get_speech_provider()
    return {
        "configured": provider is not None,
        "provider": {"name": provider.name, "model": provider.model} if provider else None,
        "languages": offered_languages(),
        "unsupported_languages": unsupported_languages(),
        "max_participants": MAX_PARTICIPANTS,
        "max_session_minutes": s.max_session_minutes,
        "max_audio_minutes": s.max_audio_minutes_per_person,
        "require_login": s.require_login,
        "audio": {"input": "pcm16le mono 16000 Hz", "output": "pcm16le mono 24000 Hz", "frame_ms": 100},
    }


@router.post("/rooms", response_model=SeatResponse)
def create_room(req: ParticipantRequest, request: Request):
    user = _check(req, request)
    try:
        room, p, token = rooms.create_room(name=req.name, speak=req.speak, listen=req.listen,
                                           client=_client(request), user_id=user["id"] if user else None)
    except LiveTalkError as exc:
        raise _app_error(exc)
    return _seat(room, p, token)


@router.post("/rooms/{room_id}/join", response_model=SeatResponse)
def join_room(room_id: str, req: ParticipantRequest, request: Request):
    user = _check(req, request)
    try:
        room, p, token = rooms.join_room(room_id, name=req.name, speak=req.speak, listen=req.listen,
                                         client=_client(request), user_id=user["id"] if user else None)
    except LiveTalkError as exc:
        raise _app_error(exc)
    return _seat(room, p, token)


@router.websocket("/ws/{room_id}")
async def livetalk_socket(websocket: WebSocket, room_id: str):
    await service.serve(websocket, room_id)
