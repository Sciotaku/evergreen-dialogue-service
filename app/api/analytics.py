from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from app.functions.database import get_db
from app.services.analytics import AnalyticsService
from app.middleware.firebase_auth import get_current_user

router = APIRouter()

class EventCreate(BaseModel):
    dialogue_id: str
    event_type: str
    page_id: Optional[str] = None
    metadata_json: Optional[str] = None

@router.post("/events")
def track_event(event: EventCreate, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    """
    Track a user event (e.g. view_page)
    """
    return AnalyticsService.track_event(
        db, 
        event.dialogue_id, 
        current_user['uid'], 
        event.event_type, 
        event.page_id, 
        event.metadata_json
    )

@router.get("/dialogues/{dialogue_id}/stats")
def get_dialogue_stats(dialogue_id: str, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    """
    Get aggregate stats for a dialogue
    """
    return AnalyticsService.get_dialogue_stats(db, dialogue_id)

@router.get("/dialogues/{dialogue_id}/user-progress")
def get_user_progress(dialogue_id: str, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    """
    Get current user's progress percentage
    """
    return AnalyticsService.get_user_progress(db, dialogue_id, current_user['uid'])
