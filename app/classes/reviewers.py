"""
Reviewer Pydantic Models
Request/Response schemas for reviewer operations
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ReviewerCreate(BaseModel):
    """Schema for creating a new reviewer"""
    name: str = Field(..., min_length=1, max_length=100, description="Reviewer name")


class ReviewerUpdate(BaseModel):
    """Schema for updating a reviewer"""
    name: str = Field(..., min_length=1, max_length=100, description="New reviewer name")


class ReviewerResponse(BaseModel):
    """Schema for reviewer response"""
    id: int
    name: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
