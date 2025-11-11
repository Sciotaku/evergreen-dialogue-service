# app/services/data_service.py

from ..classes.sensors import SupportedSensor
from datetime import datetime, timezone
from fastapi import HTTPException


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
    
    data = None
    match sensor:
        case SupportedSensor.ACCELEROMETER:
            # Handle accelerometer data retrieval
            data = await _get_accelerometer_data(user_id, start_time, end_time, raw)
        case SupportedSensor.GYROSCOPE:
            # Handle gyroscope data retrieval
            data = await _get_gyroscope_data(user_id, start_time, end_time, raw)
        case SupportedSensor.GPS:
            # Handle GPS data retrieval
            data = await _get_gps_data(user_id, start_time, end_time, raw)
        case SupportedSensor.BATTERY:
            # Handle battery data retrieval
            data = await _get_battery_data(user_id, start_time, end_time, raw)
        case SupportedSensor.LIGHT_SENSOR:
            # Handle light sensor data retrieval
            data = await _get_light_sensor_data(user_id, start_time, end_time, raw)
        case SupportedSensor.SCREEN_TIME:
            # Handle screen time data retrieval
            data = await _get_screen_time_data(user_id, start_time, end_time, raw)
        case SupportedSensor.SMS:
            # Handle SMS data retrieval
            data = await _get_sms_data(user_id, start_time, end_time, raw)
        case SupportedSensor.CALLS:
            # Handle calls data retrieval
            data = await _get_calls_data(user_id, start_time, end_time, raw)
        case _:
            raise HTTPException(status_code=400, detail=f"Unsupported sensor type: {sensor}")
    
    return data


async def _get_accelerometer_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for accelerometer data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}accelerometer data for user_id: {user_id}, from {start_time} to {end_time}")
    pass

async def _get_gyroscope_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for gyroscope data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}gyroscope data for user_id: {user_id}, from {start_time} to {end_time}")
    pass    

async def _get_gps_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for GPS data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}GPS data for user_id: {user_id}, from {start_time} to {end_time}")
    pass    

async def _get_battery_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for battery data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}battery data for user_id: {user_id}, from {start_time} to {end_time}")

    pass

async def _get_light_sensor_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for light sensor data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}light sensor data for user_id: {user_id}, from {start_time} to {end_time}")
    pass

async def _get_screen_time_data(user_id: str, start_time: str, end_time: str, raw: bool): 
    # Placeholder for screen time data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}screen time data for user_id: {user_id}, from {start_time} to {end_time}")
    pass

async def _get_sms_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for SMS data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}SMS data for user_id: {user_id}, from {start_time} to {end_time}")
    pass

async def _get_calls_data(user_id: str, start_time: str, end_time: str, raw: bool):
    # Placeholder for calls data retrieval logic
    print(f"Retrieving {'raw ' if raw else ''}calls data for user_id: {user_id}, from {start_time} to {end_time}")
    pass