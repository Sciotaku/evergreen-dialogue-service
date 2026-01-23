"""
Media Library API Routes
Handles upload, listing, and deletion of media in the centralized library
"""

from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File
from sqlalchemy.orm import Session
from typing import Optional

from app.classes.media_library import (
    MediaLibraryResponse,
    MediaLibraryListResponse,
    MediaUploadResponse
)
from app.functions.database import get_db
from app.services.media_library_service import MediaLibraryService
from app.services.user_service import UserService
from app.middleware.firebase_auth import get_current_user
from app.integrations.google_cloud_storage import (
    upload_library_media,
    delete_library_media,
    get_media_type,
    get_content_type
)

router = APIRouter(prefix="/media-library", tags=["Media Library"])

# Maximum file size: 50MB
MAX_FILE_SIZE = 50 * 1024 * 1024


# ============================================================================
# ROLE REQUIREMENTS
# ============================================================================

def require_admin_or_collaborator(
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Dependency to require admin or collaborator role for reading media library"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role not in ['admin', 'collaborator']:
        raise HTTPException(
            status_code=403,
            detail="Admin or collaborator access required"
        )

    return user


def require_admin(
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Dependency to require admin role for uploading/deleting media"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role != 'admin':
        raise HTTPException(
            status_code=403,
            detail="Admin access required to manage media library"
        )

    return user


# ============================================================================
# READ ENDPOINTS (Admin + Collaborator)
# ============================================================================

@router.get("", response_model=MediaLibraryListResponse)
async def list_media(
    search: Optional[str] = Query(None, description="Search by filename"),
    media_type: Optional[str] = Query(None, description="Filter by type: image, video, audio, other"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current_user=Depends(require_admin_or_collaborator),
    db: Session = Depends(get_db)
):
    """
    List all media in the library with optional filtering.

    - **search**: Filter by filename (case-insensitive)
    - **media_type**: Filter by type (image, video, audio, other)
    - **limit**: Maximum results (default 50, max 200)
    - **offset**: Pagination offset
    """
    media_items, total = MediaLibraryService.get_all_media(
        db=db,
        search=search,
        media_type=media_type,
        limit=limit,
        offset=offset
    )

    return MediaLibraryListResponse(
        media=[
            MediaLibraryResponse(
                id=str(item.id),
                filename=item.filename,
                original_filename=item.original_filename,
                media_url=item.media_url,
                media_type=item.media_type,
                file_size_bytes=item.file_size_bytes,
                content_type=item.content_type,
                uploaded_by=item.uploaded_by,
                uploaded_by_name=item.uploaded_by_name,
                created_at=item.created_at
            )
            for item in media_items
        ],
        total=total,
        limit=limit,
        offset=offset
    )


@router.get("/{media_id}", response_model=MediaLibraryResponse)
async def get_media(
    media_id: str,
    current_user=Depends(require_admin_or_collaborator),
    db: Session = Depends(get_db)
):
    """
    Get a single media item by ID.
    """
    media_item = MediaLibraryService.get_media_by_id(db, media_id)

    if not media_item:
        raise HTTPException(status_code=404, detail="Media not found")

    return MediaLibraryResponse(
        id=str(media_item.id),
        filename=media_item.filename,
        original_filename=media_item.original_filename,
        media_url=media_item.media_url,
        media_type=media_item.media_type,
        file_size_bytes=media_item.file_size_bytes,
        content_type=media_item.content_type,
        uploaded_by=media_item.uploaded_by,
        uploaded_by_name=media_item.uploaded_by_name,
        created_at=media_item.created_at
    )


# ============================================================================
# ADMIN-ONLY ENDPOINTS (Upload/Delete)
# ============================================================================

@router.post("", response_model=MediaUploadResponse, status_code=201)
async def upload_media(
    file: UploadFile = File(..., description="Media file to upload"),
    admin_user=Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Upload a new media file to the library. **Admin only**.

    Supported formats:
    - Images: jpg, jpeg, png, gif, webp, svg
    - Videos: mp4, webm, mov, avi
    - Audio: mp3, wav, ogg

    Maximum file size: 50MB
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Read file content
    file_data = await file.read()
    file_size = len(file_data)

    # Check file size
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024:.0f}MB"
        )

    if file_size == 0:
        raise HTTPException(status_code=400, detail="Empty file")

    # Determine content type
    content_type = file.content_type or get_content_type(file.filename)
    media_type = get_media_type(content_type)

    try:
        # Upload to GCS
        media_url, detected_media_type, stored_filename, unique_id = await upload_library_media(
            file_data=file_data,
            filename=file.filename,
            content_type=content_type
        )

        # Create database record
        media_item = MediaLibraryService.create_media(
            db=db,
            filename=stored_filename,
            original_filename=file.filename,
            media_url=media_url,
            media_type=detected_media_type,
            uploaded_by=admin_user.firebase_uid,
            uploaded_by_name=admin_user.name,
            file_size_bytes=file_size,
            content_type=content_type
        )

        return MediaUploadResponse(
            id=str(media_item.id),
            media_url=media_url,
            media_type=detected_media_type,
            original_filename=file.filename,
            message="Media uploaded successfully"
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload media: {str(e)}"
        )


@router.delete("/{media_id}", status_code=204)
async def delete_media(
    media_id: str,
    admin_user=Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Delete a media file from the library. **Admin only**.

    This removes both the database record and the file from storage.
    """
    # Get media item first
    media_item = MediaLibraryService.get_media_by_id(db, media_id)

    if not media_item:
        raise HTTPException(status_code=404, detail="Media not found")

    try:
        # Delete from GCS
        await delete_library_media(media_item.media_url)
    except Exception as e:
        print(f"Warning: Failed to delete from GCS: {e}")
        # Continue with DB deletion even if GCS fails

    # Delete from database
    deleted = MediaLibraryService.delete_media(db, media_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Media not found")

    return None
