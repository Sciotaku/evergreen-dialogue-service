from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime

router = APIRouter(prefix="/put", tags=["Put"])


class LocationData(BaseModel):
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    accuracy: Optional[float] = None
    heading: Optional[float] = None
    speed: Optional[float] = None
    timestamp: str


class AccelerometerData(BaseModel):
    x: float
    y: float
    z: float
    timestamp: str


class GyroscopeData(BaseModel):
    x: float
    y: float
    z: float
    timestamp: str


class DeviceData(BaseModel):
    userId: str
    location: Optional[LocationData] = None
    accelerometer: Optional[AccelerometerData] = None
    gyroscope: Optional[GyroscopeData] = None


@router.put("/update-user-data")
async def update_user_data(data: DeviceData):
    """
    Receive and process user sensor data from the mobile app.
    
    This endpoint receives location, accelerometer, and gyroscope data
    and can trigger interventions based on the data patterns.
    """
    try:
        # logs
        print(f"Received data for user: {data.userId}")
        
        if data.location:
            print(f"Location: ({data.location.latitude}, {data.location.longitude})")
        
        if data.accelerometer:
            print(f"Accelerometer: ({data.accelerometer.x}, {data.accelerometer.y}, {data.accelerometer.z})")

        if data.gyroscope:
            print(f"Gyroscope: ({data.gyroscope.x}, {data.gyroscope.y}, {data.gyroscope.z})")

        # TODO: do actual processing here
        
        response = {
            "success": True,
            "message": "Data received and processed successfully",
            "eventId": None,  # TODO: set this dynamically based on trigger relationships
            "timestamp": datetime.now().isoformat()
        }
        
        return response
        
    except Exception as e:
        print(f"❌ Error processing user data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing data: {str(e)}")
