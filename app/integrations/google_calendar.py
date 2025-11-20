from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import quote

import httpx


logger = logging.getLogger(__name__)

GOOGLE_CALENDAR_BASE_URL = "https://www.googleapis.com/calendar/v3"


class GoogleCalendarApiError(RuntimeError):
    """Raised when the Google Calendar API returns an error response."""


@dataclass(slots=True)
class GoogleCalendarEvent:
    id: Optional[str]
    start: Dict[str, Any]
    end: Dict[str, Any]
    summary: Optional[str]
    calendar_id: Optional[str]
    calendar_name: Optional[str]
    calendar_color: Optional[str]
    raw: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["raw"] = dict(self.raw)
        return payload


class GoogleCalendarClient:
    def __init__(
        self,
        *,
        access_token: str,
        http_client: httpx.AsyncClient,
    ) -> None:
        self._access_token = access_token
        self._http = http_client

    async def get_settings(self) -> Dict[str, Any]:
        return await self._get("/users/me/settings/")

    async def get_events_for_range(
        self,
        *,
        start: datetime,
        end: datetime,
        include_all_day: bool = False,
    ) -> List[GoogleCalendarEvent]:
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)

        calendar_list = await self._get("/users/me/calendarList")
        calendars: Sequence[Dict[str, Any]] = calendar_list.get("items", [])

        params = {
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
        }

        events: List[GoogleCalendarEvent] = []
        for calendar in calendars:
            calendar_id = calendar.get("id")
            if not calendar_id:
                continue

            try:
                data = await self._get(
                    f"/calendars/{quote(calendar_id, safe='')}/events",
                    params=params,
                )
            except GoogleCalendarApiError:
                logger.exception("Google Calendar: failed fetching events for calendar %s", calendar_id)
                continue

            for event in data.get("items", []):
                start_info = event.get("start") or {}
                end_info = event.get("end") or {}

                is_all_day = "date" in start_info or "date" in end_info
                if is_all_day and not include_all_day:
                    continue

                if not start_info.get("dateTime") or not end_info.get("dateTime"):
                    if not include_all_day:
                        continue

                events.append(
                    GoogleCalendarEvent(
                        id=event.get("id"),
                        start=start_info,
                        end=end_info,
                        summary=event.get("summary"),
                        calendar_id=calendar_id,
                        calendar_name=calendar.get("summary"),
                        calendar_color=calendar.get("backgroundColor"),
                        raw=event,
                    )
                )

        ordered_events = sorted(
            events,
            key=lambda evt: evt.start.get("dateTime", evt.start.get("date", "")),
        )
        return ordered_events

    async def get_events_for_day(
        self,
        *,
        base_date: Optional[datetime] = None,
    ) -> List[GoogleCalendarEvent]:
        base = base_date or datetime.now(timezone.utc)
        base = base.astimezone(timezone.utc)
        start = base.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        return await self.get_events_for_range(start=start, end=end)

    async def get_events_for_week(
        self,
        *,
        base_date: Optional[datetime] = None,
    ) -> List[GoogleCalendarEvent]:
        base = base_date or datetime.now(timezone.utc)
        base = base.astimezone(timezone.utc)
        start = base.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=7)
        return await self.get_events_for_range(start=start, end=end)

    async def get_events_for_month(
        self,
        *,
        base_date: Optional[datetime] = None,
    ) -> List[GoogleCalendarEvent]:
        base = base_date or datetime.now(timezone.utc)
        base = base.astimezone(timezone.utc)
        start = base.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=30)
        return await self.get_events_for_range(start=start, end=end)

    async def _get(
        self,
        endpoint: str,
        *,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        url = f"{GOOGLE_CALENDAR_BASE_URL}{endpoint}"
        response = await self._http.get(url, headers=self._headers(), params=params)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Google Calendar API request failed (%s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            raise GoogleCalendarApiError(f"Google Calendar API request failed for {endpoint}") from exc
        return response.json()

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
        }

