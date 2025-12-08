"""
User-related Pydantic models for API request/response validation
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    """Model for creating/registering a new user"""
    firebase_uid: str
    email: EmailStr
    name: Optional[str] = None
    picture: Optional[str] = None


class UserUpdate(BaseModel):
    """Model for updating user information"""
    name: Optional[str] = None
    picture: Optional[str] = None


class UserResponse(BaseModel):
    """Model for user response"""
    firebase_uid: str
    email: str
    name: Optional[str] = None
    picture: Optional[str] = None
    role: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class UserRoleUpdate(BaseModel):
    """Model for updating user role (admin only)"""
    role: str = Field(..., description="Role: student, admin, or collaborator")


class AuthResponse(BaseModel):
    """Response after successful authentication/registration"""
    user: UserResponse
    is_new_user: bool
    message: str
