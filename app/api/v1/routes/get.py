# app/api/v1/routes/get.py

from fastapi import APIRouter, Query
import asyncio
from ....services.sensor_service import handle_data_request
from ....classes.sensors import SupportedSensor

router = APIRouter(prefix="/get", tags=["Get"])

# Health check endpoint
@router.get("/health")
def health_check():
    return {"status": "OK"}

# GET data
@router.get("/data")
async def get_data(
    sensor: SupportedSensor = Query(..., description="Sensor name"),
    start_time: str = Query(..., description="Start time"),
    end_time: str = Query(..., description="End time"),
    user_id: str = Query(..., description="User ID"),
    raw: bool = Query(False, description="Return raw data if true")
):
    data = await handle_data_request(sensor, start_time, end_time, user_id, raw)
    return {"message": f"Data retrieved for sensor {sensor} from {start_time} to {end_time} for user {user_id}", "data": data}

