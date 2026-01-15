"""
Pydantic models for edit log API responses.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class EditLogResponse(BaseModel):
    """Response model for a single edit log entry"""
    log_id: str
    dialogue_id: str
    user_uid: str
    user_email: Optional[str] = None
    action: str
    changes_summary: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True  # Allows creation from SQLAlchemy models


class EditLogDetailResponse(EditLogResponse):
    """Extended response model including old/new dialogue_json"""
    old_dialogue_json: Optional[dict] = None
    new_dialogue_json: Optional[dict] = None
