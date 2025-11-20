from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Dict, Optional, Protocol


@dataclass(slots=True)
class CanvasCredentials:
    access_token: str
    instance_url: Optional[str] = None


@dataclass(slots=True)
class GoogleCalendarCredentials:
    access_token: str


class TokenStore(Protocol):
    async def get_canvas_credentials(self, user_id: str) -> Optional[CanvasCredentials]:
        ...

    async def get_google_calendar_credentials(self, user_id: str) -> Optional[GoogleCalendarCredentials]:
        ...


class InMemoryTokenStore:
    """Simple in-memory token store useful for testing or development."""

    def __init__(self) -> None:
        self._canvas_tokens: Dict[str, CanvasCredentials] = {}
        self._gcal_tokens: Dict[str, GoogleCalendarCredentials] = {}
        self._lock = asyncio.Lock()

    async def get_canvas_credentials(self, user_id: str) -> Optional[CanvasCredentials]:
        async with self._lock:
            return self._canvas_tokens.get(user_id)

    async def get_google_calendar_credentials(self, user_id: str) -> Optional[GoogleCalendarCredentials]:
        async with self._lock:
            return self._gcal_tokens.get(user_id)

    async def set_canvas_credentials(self, user_id: str, credentials: CanvasCredentials) -> None:
        async with self._lock:
            self._canvas_tokens[user_id] = credentials

    async def set_google_calendar_credentials(
        self,
        user_id: str,
        credentials: GoogleCalendarCredentials,
    ) -> None:
        async with self._lock:
            self._gcal_tokens[user_id] = credentials

