from fastapi import APIRouter, HTTPException, Depends
from typing import List
from datetime import datetime

#from app.classes.dataclasses import DeviceData, LocationData, AccelerometerData, GyroscopeData
from app.classes.schema import DataPointCreate, DataPointResponse
from app.classes.dataclasses import DeviceData
from app.functions.database import get_db
from app.models import sensor_models

from sqlalchemy.orm import Session

router = APIRouter(prefix="/put", tags=["Put"])

TABLE_MAP = {
    "accelerometer": sensor_models.AccelerometerData,
    "gps": sensor_models.GPSData,
    "gyroscope": sensor_models.GyroscopeData,
    "battery": sensor_models.BatteryData,
    "light-sensor": sensor_models.LightSensorData,
    "screen-time": sensor_models.ScreenTimeData,
    "sms": sensor_models.SMSData,
    "calls": sensor_models.CallsData,
    "healthkit": sensor_models.HealthKitData,
}


@router.put("/update-user-data", response_model=dict)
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
        print(f"❌ Error processing user data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing data: {str(e)}")