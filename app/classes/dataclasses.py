# app/classes/dataclasses.py
# Centralized data classes file 

from pydantic import BaseModel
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
