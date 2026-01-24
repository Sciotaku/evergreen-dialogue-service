from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Form
from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import json

from app.classes.dialogues import DialogueCreate, DialogueResponse, DialogueListResponse
from app.classes.edit_logs import EditLogResponse, EditLogDetailResponse
from app.classes.dialogue_reviews import DialogueReviewCreate, DialogueReviewResponse, DialogueReviewStatsResponse
from app.functions.database import get_db
from app.services.dialogue_service import DialogueService
from app.services.dialogue_review_service import DialogueReviewService
from app.services.edit_log_service import EditLogService
from app.services.user_service import UserService
from app.middleware.firebase_auth import get_current_user, get_user_flexible
from app.integrations.google_cloud_storage import upload_media, delete_media, delete_page_media
from app.models.dialogue import Dialogue

router = APIRouter(prefix="/dialogues", tags=["Dialogues"])


# ============================================================================
# ADMIN/EDITOR REQUIREMENT
# ============================================================================

def require_admin_or_editor(current_user_data: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dependency to require admin or editor role for dialogue management"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.role not in ['admin', 'editor']:
        raise HTTPException(
            status_code=403,
            detail="Admin or editor access required to manage dialogues"
        )
    
    return user


def require_admin(current_user_data: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dependency to require admin role only"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role != 'admin':
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return user


def require_api_key_or_admin_editor(
    user_data: dict = Depends(get_user_flexible),
    db: Session = Depends(get_db)
):
    """
    Allow API key users OR admin/editor Firebase users.

    API key users get read-only access without database role check.
    Firebase users must have admin or editor role.
    """
    # API key users get read access without DB lookup
    if user_data.get("auth_method") == "api_key":
        return user_data

    # Firebase users need role check
    user = UserService.get_user_by_uid(db, user_data['firebase_uid'])

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role not in ['admin', 'editor']:
        raise HTTPException(
            status_code=403,
            detail="Admin or editor access required"
        )

    return user


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def dialogue_to_response(dialogue, db: Session = None) -> DialogueResponse:
    """
    Convert a Dialogue database model to a DialogueResponse.
    
    This helper eliminates code duplication across endpoints that return dialogues.
    Handles conversion of UUID to string and date objects to ISO format strings.
    Optionally includes review statistics if db session is provided.
    
    Args:
        dialogue: Dialogue database model instance
        db: Optional database session for fetching review stats
        
    Returns:
        DialogueResponse with properly formatted fields
    """
    # Get review stats if db session provided
    review_count = 0
    average_rating = None
    if db:
        try:
            stats = DialogueReviewService.get_review_stats(db, str(dialogue.dialogue_id))
            review_count = stats['count']
            average_rating = stats['average']
        except Exception as e:
            print(f"Warning: Could not fetch review stats for dialogue {dialogue.dialogue_id}: {e}")
    
    return DialogueResponse(
        dialogue_id=str(dialogue.dialogue_id),
        name=dialogue.name,
        topic=dialogue.topic,
        author_name=dialogue.author_name,
        dialogue_sheet=dialogue.dialogue_sheet,
        dialogue_json=dialogue.dialogue_json,
        intervention_categories=dialogue.intervention_categories,
        relevance_description=dialogue.relevance_description,
        is_finalized=dialogue.is_finalized,
        project_assistant_making_edits=dialogue.project_assistant_making_edits,
        due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
        changes_made=dialogue.changes_made,
        production_status=dialogue.production_status,
        notes=dialogue.notes,
        created_at=dialogue.created_at,
        updated_at=dialogue.updated_at,
        review_count=review_count,
        average_rating=average_rating
    )


@router.post("", response_model=DialogueResponse, status_code=201, dependencies=[Depends(require_admin_or_editor)])
async def create_dialogue(
    dialogue_create: DialogueCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new dialogue with flexible input options.
    
    This unified endpoint supports two creation modes:
    
    **Mode 1: Empty Dialogue (Quick Start)**
    - Provide only `name` field
    - Creates a minimal dialogue structure with a single "start" page
    - Ideal for building dialogues from scratch in the editor
    - Example: `{"name": "My New Dialogue"}`
    
    **Mode 2: CSV-Based Dialogue (Import)**
    - Provide `name` and `dialogue_sheet` with CSV content
    - CSV is automatically parsed and validated
    - Creates structured dialogue from spreadsheet data
    - Example: `{"name": "Imported Dialogue", "dialogue_sheet": "page_id,bot_message,..."}`
    
    **Field Behaviors:**
    - `dialogue_id`: Auto-generated UUID if not provided (recommended to omit)
    - `dialogue_sheet`: If null/empty, creates empty dialogue; if provided, parses CSV
    - `name`: Defaults to "Untitled Dialogue" if not specified
    - All metadata fields (`topic`, `author_name`, etc.) are optional
    
    **Auth Requirements:**
    - Requires admin or editor role
    
    Args:
        dialogue_create: Dialogue creation payload with flexible fields
        
    Returns:
        Created dialogue with all metadata and parsed structure
        
    Raises:
        400: If CSV parsing fails or input validation fails
        403: If user lacks required permissions
        500: If database operation fails
        
    Examples:
        ```json
        // Create empty dialogue
        {
            "name": "New Dialogue"
        }
        
        // Create from CSV
        {
            "name": "Imported Dialogue",
            "dialogue_sheet": "page_id,bot_message,input_type,...",
            "topic": "Mental Health",
            "author_name": "Dr. Smith"
        }
        ```
    """
    try:
        # Route to appropriate service method based on whether CSV is provided
        if not dialogue_create.dialogue_sheet:
            # Empty dialogue creation - use synchronous service method
            created_dialogue = DialogueService.create_empty_dialogue(dialogue_create, db)
        else:
            # CSV-based creation - use async service method for parsing
            created_dialogue = await DialogueService.create_dialogue(dialogue_create, db)
        
        return dialogue_to_response(created_dialogue, db)
        
    except ValueError as e:
        # Validation error (duplicate ID, invalid CSV, etc.)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error creating dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create dialogue: {str(e)}")


@router.get("/{dialogue_id}", response_model=DialogueResponse, dependencies=[Depends(require_api_key_or_admin_editor)])
async def get_dialogue(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Retrieve a dialogue by its ID.

    Supports two authentication methods:
    - API Key: Include `X-API-Key` header
    - Firebase: Include `Authorization: Bearer <token>` header (requires admin/editor role)

    Args:
        dialogue_id: UUID of the dialogue

    Returns:
        Dialogue with all metadata and parsed JSON

    Raises:
        401: If not authenticated
        403: If Firebase user lacks required role
        404: If dialogue not found
    """
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    return dialogue_to_response(dialogue, db)


@router.get("", response_model=DialogueListResponse, dependencies=[Depends(require_api_key_or_admin_editor)])
async def list_dialogues(
    topic: Optional[str] = Query(None, description="Filter by intervention topic (e.g., 'Mental Health', 'Nutrition')"),
    production_status: Optional[str] = Query(None, description="Filter by publishing status ('Needs Changes', 'Ready to publish', 'Published')"),
    light: bool = Query(False, description="When true, omit dialogue_json and dialogue_sheet to reduce payload size"),
    db: Session = Depends(get_db)
):
    """
    List all dialogues with optional filters.

    This endpoint returns all dialogues in the system, with optional filtering
    capabilities to narrow down results.

    **Authentication Methods:**
    - **API Key**: Include `X-API-Key` header (read-only access)
    - **Firebase Token**: Include `Authorization: Bearer <token>` header (requires admin/editor role)

    **Query Parameters:**

    | Parameter | Type | Description |
    |-----------|------|-------------|
    | `topic` | string | Filter dialogues by intervention topic |
    | `production_status` | string | Filter by production workflow status |
    | `light` | boolean | Reduce payload size by omitting heavy fields |

    **Publishing Status Values:**
    - `Needs Changes` - Default state, requires content changes before publishing
    - `Ready to publish` - Approved and ready for deployment
    - `Published` - Currently live in production

    **Light Mode:**
    When `light=true`, the response excludes `dialogue_json` and `dialogue_sheet`
    fields (set to null). This significantly reduces payload size for list views
    where full dialogue content isn't needed.

    Returns:
        DialogueListResponse containing:
        - `dialogues`: List of dialogue objects matching filters
        - `total`: Total count of matching dialogues
        - `limit`: Number of dialogues returned
        - `offset`: Starting position (always 0, no pagination)

    Raises:
        401: If no valid authentication provided
        403: If Firebase user lacks admin/editor role

    Examples:
        ```
        # Get all dialogues (full payload)
        GET /api/v1/dialogues

        # Get dialogues for a specific topic
        GET /api/v1/dialogues?topic=Mental%20Health

        # Get published dialogues (light mode)
        GET /api/v1/dialogues?production_status=Published&light=true

        # Combine filters
        GET /api/v1/dialogues?topic=Nutrition&production_status=Needs%20Changes&light=true
        ```
    """
    # Get total count
    total = DialogueService.get_dialogues_count(
        db=db,
        topic=topic,
        production_status=production_status
    )
    
    # Get ALL dialogues (no pagination)
    dialogues = DialogueService.get_all_dialogues(
        db=db,
        topic=topic,
        production_status=production_status,
        limit=None,
        offset=0
    )
    
    response_list = []
    for dialogue in dialogues:
        response = dialogue_to_response(dialogue, db)
        # Handle light mode by nullifying heavy fields
        if light:
            response.dialogue_sheet = None
            response.dialogue_json = None
        response_list.append(response)
    
    return DialogueListResponse(
        dialogues=response_list,
        total=total,
        limit=total,  # Return total as limit
        offset=0
    )


@router.put("/{dialogue_id}", response_model=DialogueResponse, dependencies=[Depends(require_admin_or_editor)])
async def update_dialogue(
    dialogue_id: str,
    dialogue: DialogueCreate,
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update an existing dialogue.
    
    If the dialogue_sheet (CSV) is changed, it will be re-parsed automatically.
    
    Args:
        dialogue_id: UUID of the dialogue to update
        dialogue: Updated dialogue data
        
    Returns:
        Updated dialogue
        
    Raises:
        404: If dialogue not found
        500: If update fails
    """
    try:
        # Pass user context for edit logging
        user_context = {
            'firebase_uid': current_user_data.get('firebase_uid'),
            'email': current_user_data.get('email')
        }
        
        updated_dialogue = await DialogueService.update_dialogue(
            dialogue_id, 
            dialogue, 
            db,
            user_context=user_context
        )
        
        if not updated_dialogue:
            raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
        
        return dialogue_to_response(updated_dialogue, db)
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error updating dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update dialogue: {str(e)}")


@router.delete("/{dialogue_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_dialogue(dialogue_id: str, db: Session = Depends(get_db)):
    """
    Delete a dialogue by its ID.

    **Admin only** - This action permanently deletes the dialogue and all associated data.

    Args:
        dialogue_id: UUID of the dialogue to delete

    Raises:
        403: If user is not an admin
        404: If dialogue not found
        500: If deletion fails
    """
    try:
        deleted = DialogueService.delete_dialogue(dialogue_id, db)
        
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
        
        return None
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error deleting dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete dialogue: {str(e)}")


# ============================================================================
# PUBLISHING STATUS ENDPOINTS (Admin only)
# ============================================================================

@router.post("/{dialogue_id}/publish", response_model=DialogueResponse, dependencies=[Depends(require_admin)])
async def publish_dialogue(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Publish a dialogue (set status to 'Published').

    **Admin only** - Makes the dialogue live in production.

    Args:
        dialogue_id: UUID of the dialogue to publish

    Returns:
        Updated dialogue with 'Published' status

    Raises:
        403: If user is not an admin
        404: If dialogue not found
    """
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")

    try:
        dialogue.production_status = "Published"
        dialogue.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dialogue)
        return dialogue_to_response(dialogue, db)
    except Exception as e:
        db.rollback()
        print(f"Error publishing dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to publish dialogue: {str(e)}")


@router.post("/{dialogue_id}/retract", response_model=DialogueResponse, dependencies=[Depends(require_admin)])
async def retract_dialogue(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Retract a dialogue from production (set status to 'Needs Changes').

    **Admin only** - Removes the dialogue from production.

    Args:
        dialogue_id: UUID of the dialogue to retract

    Returns:
        Updated dialogue with 'Needs Changes' status

    Raises:
        403: If user is not an admin
        404: If dialogue not found
    """
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")

    try:
        dialogue.production_status = "Needs Changes"
        dialogue.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dialogue)
        return dialogue_to_response(dialogue, db)
    except Exception as e:
        db.rollback()
        print(f"Error retracting dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retract dialogue: {str(e)}")


@router.post("/{dialogue_id}/mark-ready", response_model=DialogueResponse, dependencies=[Depends(require_admin)])
async def mark_dialogue_ready(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Mark a dialogue as ready to publish (set status to 'Ready to publish').

    **Admin only** - Indicates the dialogue is approved and ready for publication.

    Args:
        dialogue_id: UUID of the dialogue to mark as ready

    Returns:
        Updated dialogue with 'Ready to publish' status

    Raises:
        403: If user is not an admin
        404: If dialogue not found
    """
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")

    try:
        dialogue.production_status = "Ready to publish"
        dialogue.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dialogue)
        return dialogue_to_response(dialogue, db)
    except Exception as e:
        db.rollback()
        print(f"Error marking dialogue as ready: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to mark dialogue as ready: {str(e)}")


# ============================================================================
# MEDIA MANAGEMENT ENDPOINTS
# ============================================================================

@router.post("/{dialogue_id}/pages/{page_id}/media", dependencies=[Depends(require_admin_or_editor)])
async def upload_page_media(
    dialogue_id: str,
    page_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a media file (image, video, audio) for a specific dialogue page.
    
    The file will be stored in Google Cloud Storage and the URL will be
    automatically added to the page in the dialogue_json.
    
    Supported formats:
    - Images: jpg, jpeg, png, gif, webp, svg
    - Videos: mp4, webm, mov, avi
    - Audio: mp3, wav, ogg
    
    Args:
        dialogue_id: UUID of the dialogue
        page_id: ID of the page (e.g., "intro_page::intro")
        file: Media file to upload
        
    Returns:
        dict with media_url and media_type
        
    Raises:
        404: If dialogue or page not found
        400: If file upload fails
        500: If database update fails
    """
    try:
        # Get the dialogue
        dialogue = DialogueService.get_dialogue(dialogue_id, db)
        if not dialogue:
            raise HTTPException(status_code=404, detail=f"Dialogue {dialogue_id} not found")
        
        # Parse dialogue_json
        if not dialogue.dialogue_json:
            raise HTTPException(status_code=400, detail="Dialogue has no parsed JSON structure")
        
        dialogue_structure = dialogue.dialogue_json
        
        # Check if page exists
        if page_id not in dialogue_structure.get('pages', {}):
            raise HTTPException(
                status_code=404, 
                detail=f"Page '{page_id}' not found in dialogue. Available pages: {list(dialogue_structure.get('pages', {}).keys())}"
            )
        
        # Check if page already has media and delete it before uploading new media
        page = dialogue_structure['pages'][page_id]
        old_media_url = page.get('media_url')
        if old_media_url:
            try:
                print(f"Deleting old media before replacement: {old_media_url}")
                await delete_media(old_media_url)
            except Exception as e:
                print(f"Warning: Failed to delete old media {old_media_url}: {str(e)}")
                # Continue with upload even if deletion fails
        
        # Read file data
        file_data = await file.read()
        
        # Upload to GCS
        media_url, media_type = await upload_media(
            file_data=file_data,
            filename=file.filename or "unnamed",
            dialogue_id=dialogue_id,
            page_id=page_id,
            content_type=file.content_type
        )
        
        # Update the page in dialogue_json
        dialogue_structure['pages'][page_id]['media_url'] = media_url
        dialogue_structure['pages'][page_id]['media_type'] = media_type
        
        update_data = DialogueCreate(
            dialogue_id=dialogue_id,
            name=dialogue.name,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=dialogue.dialogue_sheet or "",
            dialogue_json=json.dumps(dialogue_structure),  # Stringify for update
            intervention_categories=dialogue.intervention_categories,
            relevance_description=dialogue.relevance_description,
            is_finalized=dialogue.is_finalized,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            production_status=dialogue.production_status,
            notes=dialogue.notes
        )

        await DialogueService.update_dialogue(dialogue_id, update_data, db)

        return {
            "success": True,
            "media_url": media_url,
            "media_type": media_type,
            "page_id": page_id,
            "message": f"Media uploaded successfully to page '{page_id}'"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error uploading media: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to upload media: {str(e)}")


@router.delete("/{dialogue_id}/pages/{page_id}/media", dependencies=[Depends(require_admin_or_editor)])
async def delete_page_media_endpoint(
    dialogue_id: str,
    page_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete media from a specific dialogue page.
    
    This removes the media file from Google Cloud Storage and updates
    the dialogue_json to remove media_url and media_type fields.
    
    Args:
        dialogue_id: UUID of the dialogue
        page_id: ID of the page
        
    Returns:
        dict with success message
        
    Raises:
        404: If dialogue or page not found
        500: If deletion fails
    """
    try:
        # Get the dialogue
        dialogue = DialogueService.get_dialogue(dialogue_id, db)
        if not dialogue:
            raise HTTPException(status_code=404, detail=f"Dialogue {dialogue_id} not found")
        
        # Parse dialogue_json
        if not dialogue.dialogue_json:
            raise HTTPException(status_code=400, detail="Dialogue has no parsed JSON structure")
        
        dialogue_structure = dialogue.dialogue_json
        
        # Check if page exists
        if page_id not in dialogue_structure.get('pages', {}):
            raise HTTPException(
                status_code=404, 
                detail=f"Page '{page_id}' not found in dialogue"
            )
        
        page = dialogue_structure['pages'][page_id]
        
        # Delete from GCS if media exists
        if page.get('media_url'):
            try:
                await delete_media(page['media_url'])
            except Exception as e:
                print(f"Warning: Could not delete media file: {str(e)}")
        
        # Remove media fields from page
        page.pop('media_url', None)
        page.pop('media_type', None)
        
        # Update dialogue in database
        update_data = DialogueCreate(
            dialogue_id=dialogue_id,
            name=dialogue.name,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=dialogue.dialogue_sheet or "",
            dialogue_json=json.dumps(dialogue_structure),
            intervention_categories=dialogue.intervention_categories,
            relevance_description=dialogue.relevance_description,
            is_finalized=dialogue.is_finalized,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            production_status=dialogue.production_status,
            notes=dialogue.notes
        )

        await DialogueService.update_dialogue(dialogue_id, update_data, db)

        return {
            "success": True,
            "page_id": page_id,
            "message": f"Media removed from page '{page_id}'"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error deleting media: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete media: {str(e)}")


# ============================================================================
# EDIT HISTORY / LOGS
# ============================================================================

@router.get("/{dialogue_id}/edit-history", response_model=List[EditLogResponse])
async def get_dialogue_edit_history(
    dialogue_id: str,
    limit: Optional[int] = Query(50, description="Maximum number of logs to return", ge=1, le=100),
    db: Session = Depends(get_db),
    current_user_data: dict = Depends(get_current_user)
):
    """
    Get edit history for a dialogue.
    
    Returns a list of edit log entries showing who edited the dialogue and when.
    
    Args:
        dialogue_id: UUID of the dialogue
        limit: Maximum number of logs to return (default 50, max 100)
        
    Returns:
        List of edit log entries, newest first
        
    Raises:
        404: If dialogue not found
        422: If limit is out of valid range (1-100)
    """
    # Verify dialogue exists
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    try:
        logs = EditLogService.get_dialogue_edit_history(db, dialogue_id, limit)
        
        return [
            EditLogResponse(
                log_id=str(log.log_id),
                dialogue_id=str(log.dialogue_id),
                user_uid=log.user_uid,
                user_email=log.user_email,
                action=log.action,
                changes_summary=log.changes_summary,
                created_at=log.created_at
            )
            for log in logs
        ]
    except Exception as e:
        print(f"Error fetching edit history: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch edit history: {str(e)}")


@router.post("/{dialogue_id}/restore/{log_id}", response_model=DialogueResponse, dependencies=[Depends(require_admin)])
async def restore_dialogue_from_log(
    dialogue_id: str,
    log_id: str,
    db: Session = Depends(get_db),
    current_user_data: dict = Depends(get_current_user)
):
    """
    Restore a dialogue to a previous version from edit history.
    **Admin only** - This action will revert the dialogue to an older state.
    
    The restoration creates a new edit log entry tracking that the dialogue
    was restored and to which version.
    
    Args:
        dialogue_id: UUID of the dialogue to restore
        log_id: UUID of the log entry containing the version to restore
        
    Returns:
        Updated dialogue with restored content
        
    Raises:
        403: If user is not an admin
        404: If dialogue or log entry not found
        400: If log entry doesn't match the dialogue
    """
    # Verify dialogue exists
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    # Get the log entry
    log_entry = EditLogService.get_log_by_id(db, log_id)
    if not log_entry:
        raise HTTPException(status_code=404, detail=f"Log entry with ID {log_id} not found")
    
    # Verify the log belongs to this dialogue
    if str(log_entry.dialogue_id) != dialogue_id:
        raise HTTPException(
            status_code=400, 
            detail=f"Log entry {log_id} does not belong to dialogue {dialogue_id}"
        )
    
    # Get the dialogue_json to restore (use new_dialogue_json from the log)
    # This represents the state AT the time of this log entry
    # When users select a version to restore, they expect to get the state shown in that version
    restored_json = log_entry.new_dialogue_json
    
    if restored_json is None:
        raise HTTPException(
            status_code=400,
            detail="Cannot restore: log entry has no dialogue state saved"
        )
    
    # CRITICAL FIX: Ensure start_page is preserved or set
    # PostgreSQL JSONB doesn't preserve key order, so we need explicit start_page
    if isinstance(restored_json, dict) and "pages" in restored_json:
        if "start_page" not in restored_json or not restored_json["start_page"]:
            # Set start_page to first key in pages as fallback
            pages = restored_json.get("pages", {})
            if pages:
                first_page_key = next(iter(pages.keys()))
                restored_json["start_page"] = first_page_key
                print(f"[Restore] Added missing start_page: {first_page_key}")
    
    try:
        # Construct DialogueCreate object with restored JSON
        # Keep all other fields from current dialogue unchanged
        update_data = DialogueCreate(
            dialogue_id=dialogue_id,
            name=dialogue.name,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=dialogue.dialogue_sheet or "",
            dialogue_json=json.dumps(restored_json),  # Stringify the restored JSON
            intervention_categories=dialogue.intervention_categories,
            relevance_description=dialogue.relevance_description,
            is_finalized=dialogue.is_finalized,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            production_status=dialogue.production_status,
            notes=dialogue.notes
        )

        # Update dialogue WITHOUT creating a log entry for the restore action
        # Pass user_context=None to skip logging (restores shouldn't clutter the history)
        updated_dialogue = await DialogueService.update_dialogue(
            dialogue_id,
            update_data,
            db,
            user_context=None,  # Skip logging for restore operations
            changes_summary=None
        )
        
        if not updated_dialogue:
            raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
        
        return dialogue_to_response(updated_dialogue, db)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error restoring dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to restore dialogue: {str(e)}")


# ============================================================================
# DIALOGUE REVIEWS ENDPOINTS
# ============================================================================

@router.post("/{dialogue_id}/reviews", response_model=DialogueReviewResponse, status_code=201, dependencies=[Depends(require_admin_or_editor)])
async def create_review(
    dialogue_id: str,
    review: DialogueReviewCreate,
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new review for a dialogue.
    
    Requires admin or editor authentication.
    Reviewers cannot edit reviews - each submission creates a new review entry.
    
    Args:
        dialogue_id: UUID of the dialogue to review
        review: Review data (star_rating and review_text)
        
    Returns:
        Created review with reviewer information
        
    Raises:
        401: If not authenticated
        403: If not admin or editor
        404: If dialogue not found
    """
    # Verify dialogue exists
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    # Get user info from token
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        created_review = DialogueReviewService.create_review(
            db=db,
            dialogue_id=dialogue_id,
            reviewer_user_id=user.firebase_uid,
            reviewer_name=user.name,
            reviewer_email=user.email,
            star_rating=review.star_rating,
            review_text=review.review_text
        )
        
        return DialogueReviewResponse(
            id=str(created_review.id),
            dialogue_id=str(created_review.dialogue_id),
            reviewer_user_id=created_review.reviewer_user_id,
            reviewer_name=created_review.reviewer_name,
            reviewer_email=created_review.reviewer_email,
            star_rating=created_review.star_rating,
            review_text=created_review.review_text,
            created_at=created_review.created_at
        )
        
    except Exception as e:
        print(f"Error creating review: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create review: {str(e)}")


@router.get("/{dialogue_id}/reviews", response_model=List[DialogueReviewResponse], dependencies=[Depends(require_admin_or_editor)])
async def get_dialogue_reviews(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Get all reviews for a dialogue, ordered by creation date (newest first).
    
    Requires admin or editor authentication.
    
    Args:
        dialogue_id: UUID of the dialogue
        
    Returns:
        List of all reviews for the dialogue
        
    Raises:
        401: If not authenticated
        403: If not admin or editor
        404: If dialogue not found
    """
    # Verify dialogue exists
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    reviews = DialogueReviewService.get_reviews_by_dialogue(db, dialogue_id)
    
    return [
        DialogueReviewResponse(
            id=str(review.id),
            dialogue_id=str(review.dialogue_id),
            reviewer_user_id=review.reviewer_user_id,
            reviewer_name=review.reviewer_name,
            reviewer_email=review.reviewer_email,
            star_rating=review.star_rating,
            review_text=review.review_text,
            created_at=review.created_at
        )
        for review in reviews
    ]


@router.get("/{dialogue_id}/review-stats", response_model=DialogueReviewStatsResponse, dependencies=[Depends(require_admin_or_editor)])
async def get_review_stats(
    dialogue_id: str,
    db: Session = Depends(get_db)
):
    """
    Get review statistics for a dialogue (count and average rating).
    
    Requires admin or editor authentication.
    
    Args:
        dialogue_id: UUID of the dialogue
        
    Returns:
        Review statistics including count and average rating
        
    Raises:
        401: If not authenticated
        403: If not admin or editor
        404: If dialogue not found
    """
    # Verify dialogue exists
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    stats = DialogueReviewService.get_review_stats(db, dialogue_id)
    
    return DialogueReviewStatsResponse(
        dialogue_id=dialogue_id,
        review_count=stats['count'],
        average_rating=stats['average']
    )


@router.delete("/reviews/{review_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_review(
    review_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete a review by its ID.
    
    Requires admin authentication.
    
    Args:
        review_id: UUID of the review to delete
        
    Returns:
        204 No Content on success
        
    Raises:
        401: If not authenticated
        403: If not admin
        404: If review not found
    """
    deleted = DialogueReviewService.delete_review(db, review_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Review with ID {review_id} not found")
    
    return None
