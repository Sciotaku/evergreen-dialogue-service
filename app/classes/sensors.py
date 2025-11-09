# app/classes/sensors.py

from enum import Enum

class SupportedSensor(str, Enum):
    ACCELEROMETER = "accelerometer"
    GYROSCOPE = "gyroscope"
    GPS = "gps"
    BATTERY = "battery"
    LIGHT_SENSOR = "light_sensor"
    SCREEN_TIME = "screen_time"
    SMS = "sms"
    CALLS = "calls"