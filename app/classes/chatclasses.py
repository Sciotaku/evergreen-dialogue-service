# app/classes/chatclasses.py
# Centralized chat classes file 

from pydantic import BaseModel
from typing import List, Optional, Any, Dict, Union
from enum import Enum
from datetime import datetime

# Enumerations
class ChatWidgetType(str, Enum):
    """Enumeration for chat widget types"""
    # General types
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    ITEM_LIST = "itemList"
    DETAILED_ITEM_LIST = "detailedItemList"
    SLIDER = "slider"
    CHOICE = "choice"
    BUTTON = "button"
    
    # Sensor widgets
    CANVAS = "canvas"
    CALENDAR = "calendar"
    WEATHER = "weather"
    BPM = "bpm"
    
    # Specialized widgets
    MAP = "map"
    TIMER = "timer"

# Base Widget Class
class ChatWidget(BaseModel):
    """Base abstract class for chat widgets"""
    type: ChatWidgetType
    
    class Config:
        use_enum_values = True

# Chat Message Class
class ChatMessage(BaseModel):
    """Data class for a chat message"""
    id: str
    widgets: List[ChatWidget]
    timestamp: str


# Widget Data Classes

class TextWidget(ChatWidget):
    """Text widget data"""
    type: ChatWidgetType = ChatWidgetType.TEXT
    data: str  # text content


class ImageWidget(ChatWidget):
    """Image widget data"""
    type: ChatWidgetType = ChatWidgetType.IMAGE
    data: str  # URL


class AudioWidget(ChatWidget):
    """Audio widget data"""
    type: ChatWidgetType = ChatWidgetType.AUDIO
    data: str  # URL


class ItemListItem(BaseModel):
    """Item in an item list"""
    image_url: str
    title: str
    description: str
    action_url: str


class ItemListWidget(ChatWidget):
    """Item list widget data"""
    type: ChatWidgetType = ChatWidgetType.ITEM_LIST
    data: List[ItemListItem]


class DetailedItemListItem(BaseModel):
    """Detailed item in a detailed item list"""
    image_url: str
    title: str
    description: str
    metadata: Dict[str, str]
    action_url: str


class DetailedItemListWidget(ChatWidget):
    """Detailed item list widget data"""
    type: ChatWidgetType = ChatWidgetType.DETAILED_ITEM_LIST
    data: List[DetailedItemListItem]


class SliderWidgetData(BaseModel):
    """Slider widget configuration"""
    name: str
    min: float
    max: float
    initial_value: float
    show_value: bool
    start_label: str
    end_label: str
    icon_url: Optional[str] = None


class SliderWidget(ChatWidget):
    """Slider widget data"""
    type: ChatWidgetType = ChatWidgetType.SLIDER
    data: SliderWidgetData


class ChoiceWidgetData(BaseModel):
    """Choice widget configuration"""
    prompt: str
    options: List[str]
    multi_select: bool = False


class ChoiceWidget(ChatWidget):
    """Choice widget data"""
    type: ChatWidgetType = ChatWidgetType.CHOICE
    data: ChoiceWidgetData


class ButtonWidgetData(BaseModel):
    """Button widget configuration"""
    label: str
    action_url: str


class ButtonWidget(ChatWidget):
    """Button widget data"""
    type: ChatWidgetType = ChatWidgetType.BUTTON
    data: ButtonWidgetData


# Canvas Widget Classes
class CanvasItemType(str, Enum):
    """Enumeration for Canvas item types"""
    COURSE = "course"
    ASSIGNMENT = "assignment"
    ANNOUNCEMENT = "announcement"

class CanvasCourseItem(BaseModel):
    """Canvas course item"""
    type: CanvasItemType = CanvasItemType.COURSE
    title: str
    code: str
    grade: str


class CanvasAssignmentItem(BaseModel):
    """Canvas assignment item"""
    type: CanvasItemType = CanvasItemType.ASSIGNMENT
    course_code: str
    title: str
    due_date: datetime
    status: str
    grade: str


class CanvasAnnouncementItem(BaseModel):
    """Canvas announcement item"""
    type: CanvasItemType = CanvasItemType.ANNOUNCEMENT
    course_code: str
    title: str
    date: datetime
    content: str


class CanvasWidget(ChatWidget):
    """Canvas widget data"""
    type: ChatWidgetType = ChatWidgetType.CANVAS
    data: List[Union[CanvasCourseItem, CanvasAssignmentItem, CanvasAnnouncementItem]]


# Calendar Widget Classes

class CalendarEvent(BaseModel):
    """Calendar event"""
    title: str
    description: str
    date: datetime
    location: str


class CalendarWidgetData(BaseModel):
    """Calendar widget configuration"""
    events: List[CalendarEvent]


class CalendarWidget(ChatWidget):
    """Calendar widget data"""
    type: ChatWidgetType = ChatWidgetType.CALENDAR
    data: CalendarWidgetData


# Weather Widget Classes

class WeatherWidgetData(BaseModel):
    """Weather widget configuration"""
    location: str
    temperature: str
    condition: str
    humidity: str
    wind_speed: str


class WeatherWidget(ChatWidget):
    """Weather widget data"""
    type: ChatWidgetType = ChatWidgetType.WEATHER
    data: WeatherWidgetData


# BPM Widget Classes

class BpmWidgetData(BaseModel):
    """BPM widget configuration"""
    current_bpm: int
    timestamp: datetime


class BpmWidget(ChatWidget):
    """BPM (heart rate) widget data"""
    type: ChatWidgetType = ChatWidgetType.BPM
    data: BpmWidgetData


# Map Widget Classes

class MapCoordinate(BaseModel):
    """Map coordinate"""
    latitude: float
    longitude: float


class MapMarker(BaseModel):
    """Map marker"""
    latitude: float
    longitude: float
    label: str
    label_icon: str


class MapWidgetData(BaseModel):
    """Map widget configuration"""
    center: MapCoordinate
    zoom_level: int
    markers: List[MapMarker]


class MapWidget(ChatWidget):
    """Map widget data"""
    type: ChatWidgetType = ChatWidgetType.MAP
    data: MapWidgetData


# Timer Widget Classes
class TimerMode(str, Enum):
    """Enumeration for timer modes"""
    COUNTDOWN = "countdown"
    STOPWATCH = "stopwatch"

class TimerWidgetData(BaseModel):
    """Timer widget configuration"""
    mode: TimerMode
    duration_seconds: int
    start_time: datetime


class TimerWidget(ChatWidget):
    """Timer widget data"""
    type: ChatWidgetType = ChatWidgetType.TIMER
    data: TimerWidgetData
