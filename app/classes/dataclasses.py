# app/classes/dataclasses.py
# Centralized data classes file 

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DeviceData(BaseModel):
    """Data class for device information"""
    user_id: str
    timestamp: str

class LocationData(DeviceData):
    """Data class for location information"""
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    accuracy: Optional[float] = None
    heading: Optional[float] = None
    speed: Optional[float] = None


class AccelerometerData(DeviceData):
    """Data class for accelerometer information"""
    x: float
    y: float
    z: float

class GyroscopeData(DeviceData):
    """Data class for gyroscope information"""
    x: float
    y: float
    z: float


class IntegrationTokens(BaseModel):
    """Data class for integration tokens (Canvas, Google Calendar)"""
    canvas_access_token: str | None = Field(default=None, alias="canvasAccessToken")
    canvas_instance_url: str | None = Field(default=None, alias="canvasInstanceUrl")
    google_calendar_access_token: str | None = Field(
        default=None,
        alias="googleCalendarAccessToken",
    )

    class Config:
        populate_by_name = True


class DevicePayload(DeviceData):
    """Device data payload with optional integration tokens"""
    integrations: IntegrationTokens | None = None


# === Dialogue/Chat Models === #
class DialogueChip(BaseModel):
    """A single chip option in a dialogue"""
    label: str
    next_page: str


class DialoguePage(BaseModel):
    """A single page in a dialogue conversation"""
    bot_message: str
    input_type: str  # 'chips' or 'free'
    chips: list[DialogueChip] = []


class DialogueStructure(BaseModel):
    """Complete dialogue structure"""
    pages: dict[str, DialoguePage]
