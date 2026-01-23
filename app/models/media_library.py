"""
Media Library Database Model
Stores metadata for media files uploaded to the centralized library
"""

import uuid
from sqlalchemy import Column, String, DateTime, Text, BigInteger
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.functions.database import Base


class MediaLibrary(Base):
    """
    Media library model for storing media file metadata.

    Media files are stored in GCS at library/{id}/{original_filename}
    This table tracks metadata and enables search/filtering.
    """
    __tablename__ = "media_library"

    # Primary key - UUID
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # File information
    filename = Column(String(255), nullable=False)  # Stored filename (uuid-based)
    original_filename = Column(String(255), nullable=False)  # User-friendly display name
    media_url = Column(Text, nullable=False, unique=True)  # Full GCS public URL
    media_type = Column(String(50), nullable=False)  # 'image', 'video', 'audio', 'other'
    file_size_bytes = Column(BigInteger)  # File size for display
    content_type = Column(String(100))  # MIME type

    # Uploader information
    uploaded_by = Column(String(255), nullable=False)  # firebase_uid of uploader
    uploaded_by_name = Column(String(255))  # Display name for UI

    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<MediaLibrary(id={self.id}, filename={self.original_filename}, type={self.media_type})>"

    def to_dict(self):
        """Convert model to dictionary for API responses"""
        return {
            "id": str(self.id),
            "filename": self.filename,
            "original_filename": self.original_filename,
            "media_url": self.media_url,
            "media_type": self.media_type,
            "file_size_bytes": self.file_size_bytes,
            "content_type": self.content_type,
            "uploaded_by": self.uploaded_by,
            "uploaded_by_name": self.uploaded_by_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
