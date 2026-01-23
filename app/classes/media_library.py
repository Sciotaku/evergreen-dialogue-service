"""
Pydantic schemas for Media Library API
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class MediaLibraryResponse(BaseModel):
    """Response schema for a single media library item"""
    id: str
    filename: str
    original_filename: str
    media_url: str
    media_type: str  # 'image', 'video', 'audio', 'other'
    file_size_bytes: Optional[int] = None
    content_type: Optional[str] = None
    uploaded_by: str
    uploaded_by_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MediaLibraryListResponse(BaseModel):
    """Response schema for paginated media library list"""
    media: List[MediaLibraryResponse]
    total: int
    limit: int
    offset: int


class MediaUploadResponse(BaseModel):
    """Response schema after successful upload"""
    id: str
    media_url: str
    media_type: str
    original_filename: str
    message: str
