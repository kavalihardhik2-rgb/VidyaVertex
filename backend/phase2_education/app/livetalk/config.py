"""LiveTalk settings, read from environment variables (backend/.env). Kept apart from the shared settings so the
rest of Vidya Vertex is unaffected. The provider key stays on the server and is never sent to the browser."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _codes(name: str) -> tuple[str, ...]:
    return tuple(c.strip().lower() for c in os.getenv(name, "").split(",") if c.strip())


@dataclass(frozen=True)
class LiveTalkSettings:
    # "gemini" (Gemini Live Translate). The adapter in provider.py can be swapped without touching the frontend.
    provider: str = field(default_factory=lambda: os.getenv("LIVETALK_PROVIDER", "gemini").strip().lower())
    # A dedicated key may be set; otherwise the Gemini key the rest of the app uses.
    api_key: str = field(default_factory=lambda: (os.getenv("LIVETALK_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip())
    model: str = field(default_factory=lambda: os.getenv("LIVETALK_MODEL", "gemini-4-live-translate").strip())
    # Tried in order when the main model cannot be reached (overloaded, rate-limited, withdrawn). Empty: no fallback.
    fallback_models: tuple[str, ...] = field(default_factory=lambda: tuple(
        m.strip() for m in os.getenv("LIVETALK_FALLBACK_MODELS", "gemini-3.5-live-translate-preview").split(",")
        if m.strip()))
    # Empty means every language the provider supports that this project also lists (see languages.py).
    languages: tuple[str, ...] = field(default_factory=lambda: _codes("LIVETALK_LANGUAGES"))
    require_login: bool = field(default_factory=lambda: os.getenv("LIVETALK_REQUIRE_LOGIN", "0") == "1")

    # Cost and abuse limits
    max_active_rooms: int = field(default_factory=lambda: _int("LIVETALK_MAX_ACTIVE_ROOMS", 10))
    max_rooms_per_client: int = field(default_factory=lambda: _int("LIVETALK_MAX_ROOMS_PER_CLIENT", 5))
    room_requests_per_minute: int = field(default_factory=lambda: _int("LIVETALK_ROOM_REQUESTS_PER_MINUTE", 10))
    max_session_minutes: int = field(default_factory=lambda: _int("LIVETALK_MAX_SESSION_MINUTES", 30))
    max_audio_minutes_per_person: int = field(default_factory=lambda: _int("LIVETALK_MAX_AUDIO_MINUTES", 30))
    # A room nobody has joined, or that everyone has left, is closed after this long.
    idle_room_minutes: int = field(default_factory=lambda: _int("LIVETALK_IDLE_ROOM_MINUTES", 5))
    # How long a dropped participant keeps their seat while their browser reconnects.
    reconnect_grace_seconds: int = field(default_factory=lambda: _int("LIVETALK_RECONNECT_GRACE_SECONDS", 60))
    # Reconnection attempts to the translation provider before the stream is reported as failed.
    max_provider_reconnects: int = field(default_factory=lambda: _int("LIVETALK_MAX_PROVIDER_RECONNECTS", 3))
    # A translation stream with no microphone audio for this long is closed (it reopens on the next audio).
    stream_idle_seconds: int = field(default_factory=lambda: _int("LIVETALK_STREAM_IDLE_SECONDS", 20))

    @property
    def models(self) -> tuple[str, ...]:
        """The main model followed by its fallbacks, without repeats."""
        return tuple(dict.fromkeys((self.model, *self.fallback_models)))

    @property
    def configured(self) -> bool:
        return bool(self.api_key)


_settings: LiveTalkSettings | None = None


def get_livetalk_settings() -> LiveTalkSettings:
    global _settings
    if _settings is None:
        _settings = LiveTalkSettings()
    return _settings


def reset_livetalk_settings() -> None:
    global _settings
    _settings = None
