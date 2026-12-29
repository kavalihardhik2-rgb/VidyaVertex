"""Request and response shapes for the LiveTalk HTTP endpoints. WebSocket messages are documented in router.py."""
from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

_NAME_RE = re.compile(r"[\x00-\x1f\x7f<>]")


class ParticipantRequest(BaseModel):
    name: str = Field(default="", max_length=40)
    speak: str = Field(min_length=2, max_length=8, description="Language this person speaks (project code, e.g. 'en').")
    listen: str = Field(min_length=2, max_length=8, description="Language this person wants to hear (e.g. 'kn').")

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return _NAME_RE.sub("", v).strip()[:40]

    @field_validator("speak", "listen")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


class SeatResponse(BaseModel):
    room_id: str
    participant_id: str
    # Proves this browser holds the seat. Sent as the first WebSocket message, never in a URL.
    token: str
    role: str
    expires_in_seconds: int
    max_session_minutes: int
