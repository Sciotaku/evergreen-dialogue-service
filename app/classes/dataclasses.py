# app/classes/dataclasses.py
# Centralized data classes file 

from pydantic import BaseModel
from typing import Optional


class LocationData(BaseModel):
    """Data class for location information"""
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    accuracy: Optional[float] = None
    heading: Optional[float] = None
    speed: Optional[float] = None
    timestamp: str


class AccelerometerData(BaseModel):
    """Data class for accelerometer information"""
    x: float
    y: float
    z: float
    timestamp: str


class GyroscopeData(BaseModel):
    """Data class for gyroscope information"""
    x: float
    y: float
    z: float
    timestamp: str


class DeviceData(BaseModel):
    """Data class for device information"""
    userId: str
    location: Optional[LocationData] = None
    accelerometer: Optional[AccelerometerData] = None
    gyroscope: Optional[GyroscopeData] = None
