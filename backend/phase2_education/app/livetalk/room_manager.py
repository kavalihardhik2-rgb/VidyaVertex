"""In-memory LiveTalk rooms: two seats each, a short room code, and a secret token per seat.

Nothing about a conversation is written to disk: no audio, no captions. Rooms live in this server process only
(like the app's rate limiter), which suits one server process; several processes would need a shared store.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Optional

from .config import get_livetalk_settings
from .provider import LiveTalkError

# No 0/O, 1/I/L: easy to read aloud and type on a phone.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
MAX_PARTICIPANTS = 2


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalise_code(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


@dataclass
class Participant:
    id: str
    token_hash: str
    name: str
    speak: str
    listen: str
    role: str  # "host" or "guest"
    client: str
    user_id: Optional[int] = None
    connection: Any = None  # the live Connection (service.py) while a WebSocket is open
    left_at: Optional[float] = None
    audio_seconds: float = 0.0

    def public(self) -> dict:
        return {"id": self.id, "name": self.name or ("Host" if self.role == "host" else "Guest"), "speak": self.speak,
                "listen": self.listen, "role": self.role, "connected": self.connection is not None}


@dataclass
class Room:
    id: str
    client: str
    created: float = field(default_factory=time.monotonic)
    started: Optional[float] = None  # when the second person first connected
    last_active: float = field(default_factory=time.monotonic)
    participants: dict[str, Participant] = field(default_factory=dict)
    closed: bool = False

    def peer_of(self, pid: str) -> Optional[Participant]:
        return next((p for p in self.participants.values() if p.id != pid), None)

    def connected_count(self) -> int:
        return sum(1 for p in self.participants.values() if p.connection is not None)


class RoomManager:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self._requests: dict[str, deque] = defaultdict(deque)

    # -------------------------------------------------------------- limits
    def check_rate(self, client: str) -> None:
        limit = get_livetalk_settings().room_requests_per_minute
        now = time.monotonic()
        q = self._requests[client]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise LiveTalkError("rate_limited", "Too many LiveTalk requests. Please wait a minute and try again.")
        q.append(now)

    def sweep(self) -> list[Room]:
        """Close rooms that nobody joined, everyone left, or that ran past the session limit. Returns closed rooms
        that still have open connections, so the caller can tell those people."""
        s = get_livetalk_settings()
        now = time.monotonic()
        ended = []
        for room in list(self.rooms.values()):
            idle = room.connected_count() == 0 and now - room.last_active > s.idle_room_minutes * 60
            overtime = room.started is not None and now - room.started > s.max_session_minutes * 60
            if idle or overtime or room.closed:
                room.closed = True
                self.rooms.pop(room.id, None)
                if room.connected_count():
                    ended.append(room)
        for key in [k for k, q in self._requests.items() if not q or now - q[-1] > 60]:
            del self._requests[key]
        return ended

    # -------------------------------------------------------------- seats
    def _new_code(self) -> str:
        for _ in range(50):
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in self.rooms:
                return code
        raise LiveTalkError("server_busy", "Could not create a room code. Please try again.")

    def _seat(self, room: Room, *, name: str, speak: str, listen: str, role: str, client: str,
              user_id: Optional[int]) -> tuple[Participant, str]:
        token = secrets.token_urlsafe(32)
        p = Participant(id=secrets.token_hex(6), token_hash=_hash(token), name=name, speak=speak, listen=listen,
                        role=role, client=client, user_id=user_id)
        room.participants[p.id] = p
        room.last_active = time.monotonic()
        return p, token

    def create_room(self, *, name: str, speak: str, listen: str, client: str,
                    user_id: Optional[int]) -> tuple[Room, Participant, str]:
        s = get_livetalk_settings()
        self.sweep()
        if len(self.rooms) >= s.max_active_rooms:
            raise LiveTalkError("server_busy", "LiveTalk is at its limit of active conversations. Try again soon.")
        if sum(1 for r in self.rooms.values() if r.client == client) >= s.max_rooms_per_client:
            raise LiveTalkError("too_many_rooms", "You already have the most open LiveTalk rooms allowed. "
                                                  "End one first.")
        room = Room(id=self._new_code(), client=client)
        self.rooms[room.id] = room
        p, token = self._seat(room, name=name, speak=speak, listen=listen, role="host", client=client, user_id=user_id)
        return room, p, token

    def get_room(self, code: str) -> Room:
        self.sweep()
        room = self.rooms.get(normalise_code(code))
        if room is None or room.closed:
            raise LiveTalkError("room_not_found", "No conversation has that code, or it has ended. "
                                                  "Check the code or ask for a new one.")
        return room

    def join_room(self, code: str, *, name: str, speak: str, listen: str, client: str,
                  user_id: Optional[int]) -> tuple[Room, Participant, str]:
        room = self.get_room(code)
        if len(room.participants) >= MAX_PARTICIPANTS:
            raise LiveTalkError("room_full", "This conversation already has two people.")
        p, token = self._seat(room, name=name, speak=speak, listen=listen, role="guest", client=client, user_id=user_id)
        return room, p, token

    def authenticate(self, code: str, token: str) -> tuple[Room, Participant]:
        room = self.get_room(code)
        th = _hash(token or "")
        for p in room.participants.values():
            if hmac.compare_digest(p.token_hash, th):
                return room, p
        raise LiveTalkError("not_in_room", "This browser is not part of that conversation. Join it again with the code.")

    def leave(self, room: Room, pid: str) -> None:
        """The person ended the conversation for themselves: free their seat. The room closes when it is empty."""
        room.participants.pop(pid, None)
        room.last_active = time.monotonic()
        if not room.participants:
            room.closed = True
            self.rooms.pop(room.id, None)


rooms = RoomManager()
