from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from sqlalchemy.orm import Session

from app.classes.dialogues import DialogueCreate, DialogueResponse, DialogueListResponse
from app.functions.database import get_db
from app.services.dialogue_service import DialogueService
from app.services.user_service import UserService
from app.middleware.firebase_auth import get_current_user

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
            week=created_dialogue.week,
            team=created_dialogue.team,
            topic=created_dialogue.topic,
            author_name=created_dialogue.author_name,
            dialogue_sheet=created_dialogue.dialogue_sheet,
            tab_name=created_dialogue.tab_name,
            dialogue_json=created_dialogue.dialogue_json,
            date_added=created_dialogue.date_added.isoformat() if created_dialogue.date_added else None,
            meets_basic_requirements=created_dialogue.meets_basic_requirements,
            reviewed_status=created_dialogue.reviewed_status,
            basic_reviewer=created_dialogue.basic_reviewer,
            advanced_reviewer=created_dialogue.advanced_reviewer,
            date_of_most_recent_review=created_dialogue.date_of_most_recent_review.isoformat() if created_dialogue.date_of_most_recent_review else None,
            review_comments=created_dialogue.review_comments,
            project_assistant_making_edits=created_dialogue.project_assistant_making_edits,
            due_date_for_edits=created_dialogue.due_date_for_edits.isoformat() if created_dialogue.due_date_for_edits else None,
            changes_made=created_dialogue.changes_made,
            second_review=created_dialogue.second_review,
            production_status=created_dialogue.production_status,
            dialogflow_team_member=created_dialogue.dialogflow_team_member,
            notes_from_production_team=created_dialogue.notes_from_production_team,
            notes=created_dialogue.notes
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
        week=dialogue.week,
        team=dialogue.team,
        topic=dialogue.topic,
        author_name=dialogue.author_name,
        dialogue_sheet=dialogue.dialogue_sheet,
        tab_name=dialogue.tab_name,
        dialogue_json=dialogue.dialogue_json,
        date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
        meets_basic_requirements=dialogue.meets_basic_requirements,
        reviewed_status=dialogue.reviewed_status,
        basic_reviewer=dialogue.basic_reviewer,
        advanced_reviewer=dialogue.advanced_reviewer,
        date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
        review_comments=dialogue.review_comments,
        project_assistant_making_edits=dialogue.project_assistant_making_edits,
        due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
        changes_made=dialogue.changes_made,
        second_review=dialogue.second_review,
        production_status=dialogue.production_status,
        dialogflow_team_member=dialogue.dialogflow_team_member,
        notes_from_production_team=dialogue.notes_from_production_team,
        notes=dialogue.notes
    )


@router.get("", response_model=DialogueListResponse, dependencies=[Depends(require_admin_or_collaborator)])
async def list_dialogues(
    topic: Optional[str] = Query(None, description="Filter by intervention topic"),
    team: Optional[str] = Query(None, description="Filter by team"),
    production_status: Optional[str] = Query(None, description="Filter by production status"),
    limit: int = Query(50, ge=1, le=1000, description="Maximum number of results (default 50)"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    light: bool = Query(False, description="When true, omit dialogue_json and dialogue_sheet to reduce payload size"),
    no_pagination: bool = Query(False, description="When true, return all matching dialogues (ignore limit/offset)"),
    db: Session = Depends(get_db)
):
    """
    List all dialogues with optional filters and pagination info.
    
    Requires admin or collaborator authentication.
    
    Args:
        topic: Filter by intervention topic
        team: Filter by team
        production_status: Filter by production status (No, In Production, Needs to be put into production, Changes needed by CC)
        limit: Maximum number of results (default 50, max 1000)
        offset: Number of results to skip for pagination
        light: When true, omit dialogue_json and dialogue_sheet to reduce payload size
        no_pagination: When true, return all matching dialogues (ignore limit/offset)
        
    Returns:
        Paginated list of dialogues with total count
        
    Raises:
        401: If not authenticated
        403: If not admin or collaborator
    """
    # Get total count with same filters
    total = DialogueService.get_dialogues_count(
        db=db,
        topic=topic,
        team=team,
        production_status=production_status
    )
    
    # Determine pagination parameters
    if no_pagination:
        fetch_limit = None
        fetch_offset = 0
        response_limit = total
        response_offset = 0
    else:
        fetch_limit = limit
        fetch_offset = offset
        response_limit = limit
        response_offset = offset
    
    # Get dialogues
    dialogues = DialogueService.get_all_dialogues(
        db=db,
        topic=topic,
        team=team,
        production_status=production_status,
        limit=fetch_limit,
        offset=fetch_offset
    )
    
    response_list = []
    for dialogue in dialogues:
        response_list.append(DialogueResponse(
            dialogue_id=str(dialogue.dialogue_id),
            name=dialogue.name,
            week=dialogue.week,
            team=dialogue.team,
            topic=dialogue.topic,
            author_name=dialogue.author_name,
            dialogue_sheet=None if light else dialogue.dialogue_sheet,
            tab_name=dialogue.tab_name,
            dialogue_json=None if light else dialogue.dialogue_json,
            date_added=dialogue.date_added.isoformat() if dialogue.date_added else None,
            meets_basic_requirements=dialogue.meets_basic_requirements,
            reviewed_status=dialogue.reviewed_status,
            basic_reviewer=dialogue.basic_reviewer,
            advanced_reviewer=dialogue.advanced_reviewer,
            date_of_most_recent_review=dialogue.date_of_most_recent_review.isoformat() if dialogue.date_of_most_recent_review else None,
            review_comments=dialogue.review_comments,
            project_assistant_making_edits=dialogue.project_assistant_making_edits,
            due_date_for_edits=dialogue.due_date_for_edits.isoformat() if dialogue.due_date_for_edits else None,
            changes_made=dialogue.changes_made,
            second_review=dialogue.second_review,
            production_status=dialogue.production_status,
            dialogflow_team_member=dialogue.dialogflow_team_member,
            notes_from_production_team=dialogue.notes_from_production_team,
            notes=dialogue.notes
        ))
    
    return DialogueListResponse(
        dialogues=response_list,
        total=total,
        limit=response_limit,
        offset=response_offset
    )


@router.put("/{dialogue_id}", response_model=DialogueResponse, dependencies=[Depends(require_admin_or_collaborator)])
async def update_dialogue(
    dialogue_id: str,
    dialogue: DialogueCreate,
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
        updated_dialogue = await DialogueService.update_dialogue(dialogue_id, dialogue, db)
        
        if not updated_dialogue:
            raise HTTPException(status_code=404, detail=f"Dialogue with ID {dialogue_id} not found")
        
        return DialogueResponse(
            dialogue_id=str(updated_dialogue.dialogue_id),
            name=updated_dialogue.name,
            week=updated_dialogue.week,
            team=updated_dialogue.team,
            topic=updated_dialogue.topic,
            author_name=updated_dialogue.author_name,
            dialogue_sheet=updated_dialogue.dialogue_sheet,
            tab_name=updated_dialogue.tab_name,
            dialogue_json=updated_dialogue.dialogue_json,
            date_added=updated_dialogue.date_added.isoformat() if updated_dialogue.date_added else None,
            meets_basic_requirements=updated_dialogue.meets_basic_requirements,
            reviewed_status=updated_dialogue.reviewed_status,
            basic_reviewer=updated_dialogue.basic_reviewer,
            advanced_reviewer=updated_dialogue.advanced_reviewer,
            date_of_most_recent_review=updated_dialogue.date_of_most_recent_review.isoformat() if updated_dialogue.date_of_most_recent_review else None,
            review_comments=updated_dialogue.review_comments,
            project_assistant_making_edits=updated_dialogue.project_assistant_making_edits,
            due_date_for_edits=updated_dialogue.due_date_for_edits.isoformat() if updated_dialogue.due_date_for_edits else None,
            changes_made=updated_dialogue.changes_made,
            second_review=updated_dialogue.second_review,
            production_status=updated_dialogue.production_status,
            dialogflow_team_member=updated_dialogue.dialogflow_team_member,
            notes_from_production_team=updated_dialogue.notes_from_production_team,
            notes=updated_dialogue.notes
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
