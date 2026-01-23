from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
from enum import Enum


class BugReportStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class BugReportPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class BugReportCreate(BaseModel):
    """Schema for creating a new bug report"""
    title: str = Field(..., min_length=5, max_length=255, description="Bug title")
    description: str = Field(..., min_length=10, description="Detailed description of the bug")
    steps_to_reproduce: Optional[str] = Field(None, description="Steps to reproduce the bug")
    priority: BugReportPriority = Field(default=BugReportPriority.MEDIUM, description="Bug priority")
    browser_info: Optional[str] = Field(None, max_length=500, description="Browser/user agent info")
    page_url: Optional[str] = Field(None, max_length=500, description="URL where bug was encountered")

    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Title cannot be empty')
        return v.strip()

    @field_validator('description')
    @classmethod
    def validate_description(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Description cannot be empty')
        return v.strip()


class BugReportUpdate(BaseModel):
    """Schema for updating a bug report (admin only)"""
    status: Optional[BugReportStatus] = None
    priority: Optional[BugReportPriority] = None
    admin_notes: Optional[str] = None


class BugReportResponse(BaseModel):
    """Schema for bug report responses"""
    id: str
    reporter_uid: str
    reporter_name: str
    reporter_email: str
    title: str
    description: str
    steps_to_reproduce: Optional[str] = None
    priority: BugReportPriority
    status: BugReportStatus
    browser_info: Optional[str] = None
    page_url: Optional[str] = None
    admin_notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
