from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ....classes.dataclasses import DeviceData
from ....services.token_store import (
    CanvasCredentials,
    GoogleCalendarCredentials,
    InMemoryTokenStore,
)
from ....services.user_context_service import UserContextService

router = APIRouter(prefix="/user-data", tags=["Post"])

TOKEN_STORE = InMemoryTokenStore()
USER_CONTEXT_SERVICE = UserContextService(TOKEN_STORE)


class IntegrationTokens(BaseModel):
    canvas_access_token: str | None = Field(default=None, alias="canvasAccessToken")
    canvas_instance_url: str | None = Field(default=None, alias="canvasInstanceUrl")
    google_calendar_access_token: str | None = Field(
        default=None,
        alias="googleCalendarAccessToken",
    )

    class Config:
        populate_by_name = True


class DevicePayload(DeviceData):
    integrations: IntegrationTokens | None = None


@router.post("")
async def ingest_device_data(payload: DevicePayload):
    if not payload.userId:
        raise HTTPException(status_code=400, detail="userId is required")

    if payload.integrations:
        if payload.integrations.canvas_access_token:
            await TOKEN_STORE.set_canvas_credentials(
                payload.userId,
                CanvasCredentials(
                    access_token=payload.integrations.canvas_access_token,
                    instance_url=payload.integrations.canvas_instance_url,
                ),
            )
        if payload.integrations.google_calendar_access_token:
            await TOKEN_STORE.set_google_calendar_credentials(
                payload.userId,
                GoogleCalendarCredentials(
                    access_token=payload.integrations.google_calendar_access_token,
                ),
            )

    context = await USER_CONTEXT_SERVICE.get_user_context(payload.userId)

    return {
        "message": "User data processed",
        "userId": payload.userId,
        "context": context,
    }