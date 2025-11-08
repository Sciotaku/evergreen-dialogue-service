from fastapi import APIRouter, Depends

router = APIRouter(prefix="/get", tags=["Get"])

# Health check endpoint
@router.get("/health")
def health_check():
    return {"status": "OK"}

# GET data
@router.get("/data")
def get_data():
    return {"message": "Data retrieval endpoint"}

# GET data/accelometer
@router.get("/data/accelerometer")
def get_accelerometer_data():
    return {"message": "Accelerometer data retrieval endpoint"}

# GET data/gps
@router.get("/data/gps")
def get_gps_data():
    return {"message": "GPS data retrieval endpoint"}

# GET data/gyroscope
@router.get("/data/gyroscope")
def get_gyroscope_data():
    return {"message": "Gyroscope data retrieval endpoint"}

# GET data/battery
@router.get("/data/battery")
def get_battery_data():
    return {"message": "Battery data retrieval endpoint"}

# GET data/light-sensor
@router.get("/data/light-sensor")
def get_light_sensor_data():
    return {"message": "Light sensor data retrieval endpoint"}

# GET data/screen-time
@router.get("/data/screen-time")
def get_screen_time_data():
    return {"message": "Screen time data retrieval endpoint"}

# GET data/sms
@router.get("/data/sms")
def get_sms_data():
    return {"message": "SMS data retrieval endpoint"}

# GET data/calls
@router.get("/data/calls")
def get_calls_data():
    return {"message": "Calls data retrieval endpoint"}

# GET data/healthkit
@router.get("/data/healthkit")
def get_healthkit_data():
    return {"message": "HealthKit data retrieval endpoint"}