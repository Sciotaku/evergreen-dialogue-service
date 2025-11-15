from datetime import datetime
from typing import List
from sqlalchemy.orm import Session
from app.functions.database import sessionLocal
from app.models import sensor_models
from app.classes.schema import DataPointResponse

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

def extract(sensor: str, user: str, start: datetime, end: datetime) -> List[DataPointResponse]:
    model = TABLE_MAP[sensor] # ORM model for the specific sensor type
    with sessionLocal() as db:  # open a new database sesion
        rows = (
            db.query(model)
              .filter(model.user == user)
              .filter(model.timestamp.between(start, end))
              .order_by(model.timestamp)
              .all()
        )
        return [DataPointResponse.from_orm(row) for row in rows]
