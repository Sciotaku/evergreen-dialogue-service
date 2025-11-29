from app.models.data_point import BaseDataPoint

class AccelerometerData(BaseDataPoint):
    __tablename__ = "accelerometer_data"

class GPSData(BaseDataPoint):
    __tablename__ = "gps_data"

class GyroscopeData(BaseDataPoint):
    __tablename__ = "gyroscope_data"

class BatteryData(BaseDataPoint):
    __tablename__ = "battery_data"

class LightSensorData(BaseDataPoint):
    __tablename__ = "light_sensor_data"

class ScreenTimeData(BaseDataPoint):
    __tablename__ = "screen_time_data"

class SMSData(BaseDataPoint):
    __tablename__ = "sms_data"

class CallsData(BaseDataPoint):
    __tablename__ = "calls_data"

class HealthKitData(BaseDataPoint):
    __tablename__ = "healthkit_data"


# Mapping of sensor names to their corresponding model classes
SENSOR_MAP = {
    "accelerometer": AccelerometerData,
    "gps": GPSData,
    "gyroscope": GyroscopeData,
    "battery": BatteryData,
    "light-sensor": LightSensorData,
    "screen-time": ScreenTimeData,
    "sms": SMSData,
    "calls": CallsData,
    "healthkit": HealthKitData,
}