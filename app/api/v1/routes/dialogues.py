from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Form
from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime
import json

from app.classes.dialogues import DialogueCreate, DialogueResponse, DialogueListResponse
from app.classes.edit_logs import EditLogResponse, EditLogDetailResponse
from app.functions.database import get_db
from app.services.dialogue_service import DialogueService
from app.services.edit_log_service import EditLogService
from app.services.user_service import UserService
from app.middleware.firebase_auth import get_current_user
from app.integrations.google_cloud_storage import upload_media, delete_media, delete_page_media

router = APIRouter(prefix="/dialogues", tags=["Dialogues"])


# ============================================================================
# ADMIN/COLLABORATOR REQUIREMENT
# ============================================================================

def require_admin_or_collaborator(current_user_data: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dependency to require admin or collaborator role for dialogue management"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.role not in ['admin', 'collaborator']:
        raise HTTPException(
            status_code=403,
            detail="Admin or collaborator access required to manage dialogues"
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


@router.post("", response_model=DialogueResponse, status_code=201)
async def create_dialogue(dialogue: DialogueCreate, db: Session = Depends(get_db)): # TODO: add auth protection once all dialogues are uploaded
    """
    Create a new dialogue by parsing CSV and storing in database.
    
    The dialogue_sheet field should contain the raw CSV data as a string.
    The CSV will be automatically parsed and validated before storage.
    
    Args:
        dialogue: Dialogue metadata and raw CSV content (stringified, newline characters separate lines)
        
    Returns:
        Created dialogue with parsed JSON
        
    Raises:
        400: If dialogue_id already exists or input is invalid
        500: If parsing or database operation fails
    """
    try:
        created_dialogue = await DialogueService.create_dialogue(dialogue, db)
        
        # Convert to response model
        response = DialogueResponse(
            dialogue_id=str(created_dialogue.dialogue_id),
            name=created_dialogue.name,
            topic=created_dialogue.topic,
            author_name=created_dialogue.author_name,
            dialogue_sheet=created_dialogue.dialogue_sheet,
            dialogue_json=created_dialogue.dialogue_json,
            date_added=created_dialogue.date_added.isoformat() if created_dialogue.date_added else None,
            meets_basic_requirements=created_dialogue.meets_basic_requirements,
            reviewed_status=created_dialogue.reviewed_status,
            date_of_most_recent_review=created_dialogue.date_of_most_recent_review.isoformat() if created_dialogue.date_of_most_recent_review else None,
            review_comments=created_dialogue.review_comments,
            project_assistant_making_edits=created_dialogue.project_assistant_making_edits,
            due_date_for_edits=created_dialogue.due_date_for_edits.isoformat() if created_dialogue.due_date_for_edits else None,
            changes_made=created_dialogue.changes_made,
            second_review=created_dialogue.second_review,
            production_status=created_dialogue.production_status,
            notes=created_dialogue.notes,
            created_at=created_dialogue.created_at,
            updated_at=created_dialogue.updated_at
        )
        
        return response
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error creating dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create dialogue: {str(e)}")


@router.get("/{dialogue_id}", response_model=DialogueResponse, dependencies=[Depends(require_admin_or_collaborator)])
async def get_dialogue(
    dialogue_id: str, 
    db: Session = Depends(get_db)
):
    """
    Retrieve a dialogue by its ID.
    
    Requires admin or collaborator authentication.
    
    Args:
        dialogue_id: UUID of the dialogue
        
    Returns:
        Dialogue with all metadata and parsed JSON
        
    Raises:
        401: If not authenticated
        403: If not admin
        404: If dialogue not found
    """
    dialogue = DialogueService.get_dialogue(dialogue_id, db)
    
    if not dialogue:
        raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
    
    return DialogueResponse(
        dialogue_id=str(dialogue.dialogue_id),
        name=dialogue.name,
        topic=dialogue.topic,
        author_name=dialogue.author_name,
        dialogue_sheet=dialogue.dialogue_sheet,
        dialogue_json=dialogue.dialogue_json,
        date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
        meets_basic_requirements=dialogue.meets_basic_requirements,
        reviewed_status=dialogue.reviewed_status,
        date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
        review_comments=dialogue.review_comments,
        project_assistant_making_edits=dialogue.project_assistant_making_edits,
        due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
        changes_made=dialogue.changes_made,
        second_review=dialogue.second_review,
        production_status=dialogue.production_status,
        notes=dialogue.notes,
        created_at=dialogue.created_at,
        updated_at=dialogue.updated_at
    )


@router.get("", response_model=DialogueListResponse, dependencies=[Depends(require_admin_or_collaborator)])
async def list_dialogues(
    topic: Optional[str] = Query(None, description="Filter by intervention topic"),
    production_status: Optional[str] = Query(None, description="Filter by production status"),
    light: bool = Query(False, description="When true, omit dialogue_json and dialogue_sheet to reduce payload size"),
    db: Session = Depends(get_db)
):
    """
    List all dialogues with optional filters.
    
    Requires admin or collaborator authentication.
    
    Args:
        topic: Filter by intervention topic
        production_status: Filter by production status
        light: When true, omit dialogue_json and dialogue_sheet to reduce payload size
        
    Returns:
        All dialogues matching the filters
        
    Raises:
        401: If not authenticated
        403: If not admin or collaborator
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
        response_list.append(DialogueResponse(
            dialogue_id=str(dialogue.dialogue_id),
            name=dialogue.name,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=None if light else dialogue.dialogue_sheet,
            dialogue_json=None if light else dialogue.dialogue_json,
            date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
            meets_basic_requirements=dialogue.meets_basic_requirements,
            reviewed_status=dialogue.reviewed_status,
            date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
            review_comments=dialogue.review_comments,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            second_review=dialogue.second_review,
            production_status=dialogue.production_status,
            notes=dialogue.notes,
            created_at=dialogue.created_at,
            updated_at=dialogue.updated_at
        ))
    
    return DialogueListResponse(
        dialogues=response_list,
        total=total,
        limit=total,  # Return total as limit
        offset=0
    )


@router.put("/{dialogue_id}", response_model=DialogueResponse, dependencies=[Depends(require_admin_or_collaborator)])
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
        
        return DialogueResponse(
            dialogue_id=str(updated_dialogue.dialogue_id),
            name=updated_dialogue.name,
            topic=updated_dialogue.topic,
            author_name=updated_dialogue.author_name,
            dialogue_sheet=updated_dialogue.dialogue_sheet,
            dialogue_json=updated_dialogue.dialogue_json,
            date_added=updated_dialogue.date_added.isoformat() if updated_dialogue.date_added else None,
            meets_basic_requirements=updated_dialogue.meets_basic_requirements,
            reviewed_status=updated_dialogue.reviewed_status,
            date_of_most_recent_review=updated_dialogue.date_of_most_recent_review.isoformat() if updated_dialogue.date_of_most_recent_review else None,
            review_comments=updated_dialogue.review_comments,
            project_assistant_making_edits=updated_dialogue.project_assistant_making_edits,
            due_date_for_edits=updated_dialogue.due_date_for_edits.isoformat() if updated_dialogue.due_date_for_edits else None,
            changes_made=updated_dialogue.changes_made,
            second_review=updated_dialogue.second_review,
            production_status=updated_dialogue.production_status,
            notes=updated_dialogue.notes,
            created_at=updated_dialogue.created_at,
            updated_at=updated_dialogue.updated_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error updating dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update dialogue: {str(e)}")


@router.delete("/{dialogue_id}", status_code=204)
async def delete_dialogue(dialogue_id: str, db: Session = Depends(get_db)):
    """
    Delete a dialogue by its ID.
    
    Args:
        dialogue_id: UUID of the dialogue to delete
        
    Raises:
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
# MEDIA MANAGEMENT ENDPOINTS
# ============================================================================

@router.post("/{dialogue_id}/pages/{page_id}/media", dependencies=[Depends(require_admin_or_collaborator)])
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
            date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
            meets_basic_requirements=dialogue.meets_basic_requirements,
            reviewed_status=dialogue.reviewed_status,
            date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
            review_comments=dialogue.review_comments,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            second_review=dialogue.second_review,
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


@router.delete("/{dialogue_id}/pages/{page_id}/media", dependencies=[Depends(require_admin_or_collaborator)])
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
            date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
            meets_basic_requirements=dialogue.meets_basic_requirements,
            reviewed_status=dialogue.reviewed_status,
            date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
            review_comments=dialogue.review_comments,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            second_review=dialogue.second_review,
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
    
    try:
        # Prepare user context for logging
        user_context = {
            'firebase_uid': current_user_data.get('firebase_uid'),
            'email': current_user_data.get('email')
        }
        
        # Create a human-readable timestamp for the restored version
        restored_timestamp = log_entry.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        
        # Construct DialogueCreate object with restored JSON
        # Keep all other fields from current dialogue unchanged
        update_data = DialogueCreate(
            dialogue_id=dialogue_id,
            name=dialogue.name,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=dialogue.dialogue_sheet or "",
            dialogue_json=json.dumps(restored_json),  # Stringify the restored JSON
            date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
            meets_basic_requirements=dialogue.meets_basic_requirements,
            reviewed_status=dialogue.reviewed_status,
            date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
            review_comments=dialogue.review_comments,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            second_review=dialogue.second_review,
            production_status=dialogue.production_status,
            notes=dialogue.notes
        )
        
        # Update dialogue and log the restoration
        updated_dialogue = await DialogueService.update_dialogue(
            dialogue_id,
            update_data,
            db,
            user_context=user_context,
            changes_summary=f"Restored to version from {restored_timestamp}"
        )
        
        return updated_dialogue
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error restoring dialogue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to restore dialogue: {str(e)}")

