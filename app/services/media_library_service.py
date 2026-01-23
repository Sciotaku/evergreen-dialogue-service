"""
Media Library Service - Business logic for media library operations
"""

from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional, List, Tuple
from uuid import UUID
from app.models.media_library import MediaLibrary


class MediaLibraryService:
    """Service class for media library operations"""

    @staticmethod
    def get_media_by_id(db: Session, media_id: str) -> Optional[MediaLibrary]:
        """Get media item by ID"""
        try:
            return db.query(MediaLibrary).filter(MediaLibrary.id == UUID(media_id)).first()
        except ValueError:
            return None

    @staticmethod
    def get_media_by_url(db: Session, media_url: str) -> Optional[MediaLibrary]:
        """Get media item by URL"""
        return db.query(MediaLibrary).filter(MediaLibrary.media_url == media_url).first()

    @staticmethod
    def get_all_media(
        db: Session,
        search: Optional[str] = None,
        media_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[MediaLibrary], int]:
        """
        Get all media items with optional filtering.

        Args:
            db: Database session
            search: Search term for filename
            media_type: Filter by media type ('image', 'video', 'audio', 'other')
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            Tuple of (list of media items, total count)
        """
        query = db.query(MediaLibrary)

        # Apply filters
        if search:
            search_term = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    MediaLibrary.original_filename.ilike(search_term),
                    MediaLibrary.filename.ilike(search_term)
                )
            )

        if media_type:
            query = query.filter(MediaLibrary.media_type == media_type)

        # Get total count before pagination
        total = query.count()

        # Apply pagination and ordering
        media_items = query.order_by(MediaLibrary.created_at.desc()).offset(offset).limit(limit).all()

        return media_items, total

    @staticmethod
    def create_media(
        db: Session,
        filename: str,
        original_filename: str,
        media_url: str,
        media_type: str,
        uploaded_by: str,
        uploaded_by_name: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        content_type: Optional[str] = None
    ) -> MediaLibrary:
        """
        Create a new media library entry.

        Args:
            db: Database session
            filename: Stored filename (uuid-based)
            original_filename: User-friendly display name
            media_url: Full GCS public URL
            media_type: Type of media ('image', 'video', 'audio', 'other')
            uploaded_by: firebase_uid of uploader
            uploaded_by_name: Display name for UI
            file_size_bytes: File size
            content_type: MIME type

        Returns:
            Created MediaLibrary instance
        """
        media_item = MediaLibrary(
            filename=filename,
            original_filename=original_filename,
            media_url=media_url,
            media_type=media_type,
            uploaded_by=uploaded_by,
            uploaded_by_name=uploaded_by_name,
            file_size_bytes=file_size_bytes,
            content_type=content_type
        )

        try:
            db.add(media_item)
            db.commit()
            db.refresh(media_item)
            return media_item
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to create media library entry: {str(e)}")

    @staticmethod
    def delete_media(db: Session, media_id: str) -> bool:
        """
        Delete a media library entry.

        Args:
            db: Database session
            media_id: UUID of the media item

        Returns:
            True if deleted, False if not found
        """
        try:
            media_item = db.query(MediaLibrary).filter(MediaLibrary.id == UUID(media_id)).first()
            if not media_item:
                return False

            db.delete(media_item)
            db.commit()
            return True
        except ValueError:
            return False
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to delete media library entry: {str(e)}")
