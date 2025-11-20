from typing import List
from sqlalchemy.orm import Session
from app.functions.database import sessionLocal
from app.models import sensor_models
from app.classes.schema import DataPointResponse
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from psycopg import sql
from datetime import datetime
from app.core.settings import settings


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


APOOL = AsyncConnectionPool(
    conninfo=settings.DATABASE_URL,
    kwargs={"row_factory": dict_row},
)

async def extract(sensor: str, user: str, start: datetime, end: datetime) -> List["DataPointResponse"]:
    table = TABLE_MAP[sensor]

    query = sql.SQL("""
        SELECT *
        FROM {table}
        WHERE {user_col} = %s
          AND {ts_col} BETWEEN %s AND %s
        ORDER BY {ts_col}
    """).format(
        table=sql.Identifier(table),
        user_col=sql.Identifier(user),
        ts_col=sql.Identifier("TIMESTAMP"),
    )

    async with APOOL.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(query, (user, start, end))
            rows = await cur.fetchall()

    return [DataPointResponse(**row) for row in rows]


def extract_1(sensor: str, user: str, start: datetime, end: datetime) -> List[DataPointResponse]:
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
    
    
