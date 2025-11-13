from __future__ import annotations

from datetime import datetime, timezone
import logging
import os
from typing import Any, Dict, Optional

import httpx

from app.integrations.canvas import CanvasClient, CanvasApiError
from app.integrations.google_calendar import (
    GoogleCalendarClient,
    GoogleCalendarApiError,
)
from app.services.token_store import (
    CanvasCredentials,
    TokenStore,
)


logger = logging.getLogger(__name__)


class UserContextService:
    """Aggregates Canvas and Google Calendar context for a given user."""

    def __init__(
        self,
        token_store: TokenStore,
        *,
        canvas_instance_url: Optional[str] = None,
        http_timeout: Optional[float] = None,
    ) -> None:
        self._token_store = token_store
        self._canvas_instance_url = canvas_instance_url or os.getenv("CANVAS_INSTANCE_URL")
        self._http_timeout = http_timeout or float(os.getenv("ACADEMIC_HTTP_TIMEOUT", "15"))

    async def get_user_context(self, user_id: str) -> Dict[str, Any]:

        canvas_block: Optional[Dict[str, Any]] = None
        gcal_block: Optional[Dict[str, Any]] = None

        timeout = httpx.Timeout(self._http_timeout, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout) as http_client:
            canvas_block = await self._gather_canvas(user_id, http_client)
            gcal_block = await self._gather_google_calendar(user_id, http_client)

        response: Dict[str, Any] = {
            "canvas": canvas_block,
            "google_calendar": gcal_block,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        return response

    async def _gather_canvas(
        self,
        user_id: str,
        http_client: httpx.AsyncClient,
    ) -> Optional[Dict[str, Any]]:
        credentials = await self._token_store.get_canvas_credentials(user_id)
        if not credentials:
            logger.info("Canvas credentials missing for user %s", user_id)
            return None

        instance_url = self._resolve_canvas_instance(credentials)
        if not instance_url:
            logger.warning("Canvas instance URL missing for user %s", user_id)
            return None

        client = CanvasClient(
            access_token=credentials.access_token,
            instance_url=instance_url,
            http_client=http_client,
        )

        try:
            courses = await client.get_courses()
            assignments = await client.get_assignments([course.id for course in courses])
            events = await client.get_calendar_events()
            profile = await client.get_self_profile()
        except CanvasApiError:
            logger.exception("Failed to gather Canvas context for user %s", user_id)
            return {"error": "canvas_unavailable"}

        return {
            "profile": profile,
            "courses": [course.to_dict() for course in courses],
            "assignments": [assignment.to_dict() for assignment in assignments],
            "calendar_events": events,
        }

    async def _gather_google_calendar(
        self,
        user_id: str,
        http_client: httpx.AsyncClient,
    ) -> Optional[Dict[str, Any]]:
        credentials = await self._token_store.get_google_calendar_credentials(user_id)
        if not credentials:
            logger.info("Google Calendar credentials missing for user %s", user_id)
            return None

        client = GoogleCalendarClient(
            access_token=credentials.access_token,
            http_client=http_client,
        )

        try:
            today = await client.get_events_for_day()
            week = await client.get_events_for_week()
            month = await client.get_events_for_month()
        except GoogleCalendarApiError:
            logger.exception("Failed to gather Google Calendar context for user %s", user_id)
            return {"error": "google_calendar_unavailable"}

        return {
            "events_day": [event.to_dict() for event in today],
            "events_week": [event.to_dict() for event in week],
            "events_month": [event.to_dict() for event in month],
        }

    def _resolve_canvas_instance(self, credentials: CanvasCredentials) -> Optional[str]:
        if credentials.instance_url:
            return credentials.instance_url
        if self._canvas_instance_url:
            return self._canvas_instance_url
        return None

