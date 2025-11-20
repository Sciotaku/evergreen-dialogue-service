# app/services/data_service.py

from ..classes.sensors import SupportedSensor
from ..functions.extractions import extract
from datetime import datetime, timezone
from fastapi import HTTPException
import pandas as pd


async def handle_data_request(sensor: SupportedSensor, start_time: str, end_time: str, user_id: str, raw: bool):

    try:
        start_dt = datetime.fromtimestamp(start_time, tz=timezone.utc)
        end_dt = datetime.fromtimestamp(end_time, tz=timezone.utc)
    
    except (OverflowError, OSError, ValueError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid Unix timestamp: {e}")
    
    if end_dt < start_dt:
        raise HTTPException(status_code=400, detail=f"End time cannot be before start time")
    
    # validate user_id against database or user service once connected
    # if user_id not in valid user ids: raise HTTPException(status_code=404, detail=f"User ID {user_id} not found")

    # Map sensor types to their respective data retrieval functions
    # Update as needed with more sensors and retrieval logic
    sensor_to_function_map = {
        SupportedSensor.ACCELEROMETER: _process_accelerometer_data,
        SupportedSensor.GYROSCOPE: _process_gyroscope_data,
        SupportedSensor.GPS: _process_gps_data,
        SupportedSensor.BATTERY: _process_battery_data,
        SupportedSensor.LIGHT_SENSOR: _process_light_sensor_data,
        SupportedSensor.SCREEN_TIME: _process_screen_time_data,
        SupportedSensor.SMS: _process_sms_data,
        SupportedSensor.CALLS: _process_calls_data
    }

    raw_data = extract(sensor.value, user_id, start_time, end_time)

    if raw:
        return raw_data

    get_sensor_data_function = sensor_to_function_map.get(sensor, None)
    if get_sensor_data_function is None:
        raise HTTPException(status_code=400, detail=f"Unsupported sensor type: {sensor}")
    
    print(f"Processing data for user_id: {user_id}, from {start_time} to {end_time}")
    processed_data = await get_sensor_data_function(raw_data)
    return processed_data

async def _process_accelerometer_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for accelerometer data retrieval logic

    # accelerometer processing logic here
    # 

    pass

async def _process_gyroscope_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for gyroscope data retrieval logic
    pass    

async def _process_gps_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for GPS data retrieval logic
    pass    

async def _process_battery_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for battery data retrieval logic
    pass

async def _process_light_sensor_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for light sensor data retrieval logic
    pass

async def _process_screen_time_data(raw_data: pd.DataFrame) -> pd.DataFrame: 
    # Placeholder for screen time data retrieval logic
    pass

async def _process_sms_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for SMS data retrieval logic
    pass

async def _process_calls_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    # Placeholder for calls data retrieval logic
    pass