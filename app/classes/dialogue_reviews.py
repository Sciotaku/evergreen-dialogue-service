from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class DialogueReviewCreate(BaseModel):
    """Schema for creating a new dialogue review"""
    star_rating: int = Field(..., ge=1, le=5, description="Star rating from 1 to 5")
    review_text: str = Field(..., min_length=1, description="Review comment text")
    
    @field_validator('review_text')
    @classmethod
    def validate_review_text(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Review text cannot be empty')
        return v.strip()


class DialogueReviewResponse(BaseModel):
    """Schema for dialogue review responses"""
    id: str
    dialogue_id: str
    reviewer_user_id: str
    reviewer_name: str
    reviewer_email: str
    star_rating: int
    review_text: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class DialogueReviewStatsResponse(BaseModel):
    """Schema for dialogue review statistics"""
    dialogue_id: str
    review_count: int
    average_rating: Optional[float] = None  # None if no reviews
    
    class Config:
        from_attributes = True
