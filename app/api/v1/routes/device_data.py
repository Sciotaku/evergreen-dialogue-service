from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List
from datetime import datetime
from sqlalchemy.orm import Session

from ....services.sensor_service import handle_data_request
from ....classes.sensors import SupportedSensor
from ....classes.schema import DataPointCreate
from ....classes.dataclasses import DeviceData, DevicePayload
from ....functions.database import get_db
from ....core.settings import TOKEN_STORE, USER_CONTEXT_SERVICE
from ....services.token_store import CanvasCredentials, GoogleCalendarCredentials

from app.models.sensor_models import TABLE_MAP
from app.models import sensor_models

# === Router Definition: This file handles GET, POST and PUT requests, all to the same prefix === #
router = APIRouter(prefix="/device-data", tags=["Get", "Post", "Put"])


# === Endpoint definitions === #
# === GET === #
@router.get("", response_model=dict)
async def get_data(
    sensor: SupportedSensor = Query(..., description="Sensor name"),
    start_time: str = Query(..., description="Start time"),
    end_time: str = Query(..., description="End time"),
    user_id: str = Query(..., description="User ID"),
    raw: bool = Query(False, description="Return raw data if true")
):
    data = await handle_data_request(sensor, start_time, end_time, user_id, raw)
    return {"message": f"Data retrieved for sensor {sensor} from {start_time} to {end_time} for user {user_id}", "data": data}


# === POST === #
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


# === PUT === #
@router.put("", response_model=dict)
async def update_user_data(data: DeviceData, db: Session = Depends(get_db)):
    """
    Receive and process user sensor data from the mobile app.

    Flatten data -> store 
    
    This endpoint receives location, accelerometer, and gyroscope data
    and can trigger interventions based on the data patterns.
    """
    try:
        user = data.userId
        print(f"Received data for user: {user}")
        datapoints = []

        # Flatten location
        if data.location:
            timestamp = datetime.fromisoformat(data.location.timestamp)
            print(f"Location: ({data.location.latitude}, {data.location.longitude})")
            datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="latitude", varValue=str(data.location.latitude)))
            datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="longitude", varValue=str(data.location.longitude)))
            if data.location.altitude is not None:
                print(f"Location altitude: {data.location.altitude}")
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="altitude", varValue=str(data.location.altitude)))
            if data.location.accuracy is not None:
                print(f"Location accuracy: {data.location.accuracy}")
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="accuracy", varValue=str(data.location.accuracy)))
            if data.location.heading is not None:
                print(f"Location heading: {data.location.heading}")
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="heading", varValue=str(data.location.heading)))
            if data.location.speed is not None:
                print(f"Location speed: {data.location.speed}")
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName="speed", varValue=str(data.location.speed)))

        # Flatten accelerometer
        if data.accelerometer:
            timestamp = datetime.fromisoformat(data.accelerometer.timestamp)
            print(f"Accelerometer: ({data.accelerometer.x}, {data.accelerometer.y}, {data.accelerometer.z})")
            for axis in ["x", "y", "z"]:
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName=f"accelerometer_{axis}", varValue=getattr(data.accelerometer, axis)))

        # Flatten gyroscope
        if data.gyroscope:
            timestamp = datetime.fromisoformat(data.gyroscope.timestamp)
            print(f"Gyroscope: ({data.gyroscope.x}, {data.gyroscope.y}, {data.gyroscope.z})")
            for axis in ["x", "y", "z"]:
                datapoints.append(DataPointCreate(user=user, timestamp=timestamp, varName=f"gyroscope_{axis}", varValue=getattr(data.gyroscope, axis)))

        # Insert all datapoints into the database
        db_rows = [sensor_models.BaseDataPoint(**dp.dict()) for dp in datapoints]
        db.add_all(db_rows)
        db.commit()
        for row in db_rows:
            db.refresh(row)

        print(f"✔️ Added {len(db_rows)} datapoints to the DB")

        return {
            "success": True,
            "rows_added": len(db_rows),
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        db.rollback()
        print(f"Error processing user data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing data: {str(e)}")