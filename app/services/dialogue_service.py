from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Optional, Dict
import uuid
import json
import copy

from app.models.dialogue import Dialogue
from app.classes.dialogues import DialogueCreate, DialogueResponse
from app.functions.dialogue_parser import parse_dialogue_data
from app.services.edit_log_service import EditLogService


class DialogueService:
    """Service for managing dialogue database operations"""
    
    @staticmethod
    def _generate_dialogue_id(dialogue_data: DialogueCreate) -> uuid.UUID:
        """
        Generate or validate dialogue_id for a new dialogue.
        
        Args:
            dialogue_data: Dialogue creation payload
            
        Returns:
            UUID object for the dialogue
        """
        if dialogue_data.dialogue_id:
            return uuid.UUID(dialogue_data.dialogue_id)
        else:
            return uuid.uuid4()
    
    @staticmethod
    def create_empty_dialogue(dialogue_data: DialogueCreate, db: Session) -> Dialogue:
        """
        Create a new empty dialogue with minimal structure.
        
        This is used when no CSV data is provided - creates a starter dialogue
        with a single "start" page that can be edited in the UI.
        
        Args:
            dialogue_data: Dialogue metadata (without dialogue_sheet)
            db: Database session
            
        Returns:
            Created Dialogue object with empty structure
            
        Raises:
            ValueError: If dialogue_id already exists
            Exception: For database errors
        """
        # Generate or use provided dialogue_id
        dialogue_uuid = DialogueService._generate_dialogue_id(dialogue_data)
        
        # Check if dialogue_id already exists
        existing = db.query(Dialogue).filter(Dialogue.dialogue_id == dialogue_uuid).first()
        if existing:
            raise ValueError(f"Dialogue with ID {dialogue_uuid} already exists")
        
        # Create minimal empty dialogue structure
        empty_dialogue_json = {
            "pages": {
                "start": {
                    "bot_message": "Hello! This is a new dialogue.",
                    "input_type": "chips",
                    "chips": []
                }
            },
            "start_page": "start"
        }
        
        # Create dialogue record
        dialogue = Dialogue(
            dialogue_id=dialogue_uuid,
            name=dialogue_data.name,
            topic=dialogue_data.topic,
            author_name=dialogue_data.author_name,
            dialogue_sheet=None,
            dialogue_json=empty_dialogue_json,
            intervention_categories=dialogue_data.intervention_categories,
            relevance_description=dialogue_data.relevance_description,
            is_finalized=dialogue_data.is_finalized,
            reviewed_status=dialogue_data.reviewed_status or "Needs Review",
            date_of_most_recent_review=None,
            review_comments=dialogue_data.review_comments,
            project_assistant_making_edits=dialogue_data.project_assistant_making_edits,
            due_date_for_edits=None,
            changes_made=dialogue_data.changes_made,
            second_review=dialogue_data.second_review,
            production_status=dialogue_data.production_status or "No",
            notes=dialogue_data.notes
        )
        
        try:
            db.add(dialogue)
            db.commit()
            db.refresh(dialogue)
            return dialogue
        except IntegrityError as e:
            db.rollback()
            raise ValueError(f"Database integrity error: {str(e)}")
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to save dialogue to database: {str(e)}")
    
    @staticmethod
    async def create_dialogue(dialogue_data: DialogueCreate, db: Session) -> Dialogue:
        """
        Create a new dialogue by parsing the CSV and storing it in the database.
        
        Args:
            dialogue_data: Dialogue metadata and raw CSV content or pre-processed dialogue_json
            db: Database session
            
        Returns:
            Created Dialogue object
            
        Raises:
            ValueError: If dialogue_id already exists or parsing fails
            Exception: For other database or parsing errors
        """
        # Generate or use provided dialogue_id
        dialogue_uuid = DialogueService._generate_dialogue_id(dialogue_data)
        # Check if dialogue_id already exists
        existing = db.query(Dialogue).filter(Dialogue.dialogue_id == dialogue_uuid).first()
        if existing:
            raise ValueError(f"Dialogue with ID {dialogue_uuid} already exists")
        
        # Check if dialogue_json is already provided (pre-processed locally)
        if dialogue_data.dialogue_json:
            try:
                # Parse the stringified JSON
                parsed_json = json.loads(dialogue_data.dialogue_json)
            except Exception as e:
                raise Exception(f"Failed to parse provided dialogue_json: {str(e)}")
        # Otherwise parse the dialogue CSV to JSON
        elif dialogue_data.dialogue_sheet:
            try:
                parsed_json = await parse_dialogue_data(dialogue_data.dialogue_sheet)
            except Exception as e:
                raise Exception(f"Failed to parse dialogue CSV: {str(e)}")
        else:
            raise ValueError("Either dialogue_sheet or dialogue_json must be provided")
        
        # Convert date strings to date objects
        date_of_review = None
        if dialogue_data.date_of_most_recent_review:
            try:
                date_of_review = datetime.fromisoformat(dialogue_data.date_of_most_recent_review).date()
            except:
                pass
        
        due_date = None
        if dialogue_data.due_date_for_edits:
            try:
                due_date = datetime.fromisoformat(dialogue_data.due_date_for_edits).date()
            except:
                pass
        
        # Create dialogue record
        dialogue = Dialogue(
            dialogue_id=dialogue_uuid,
            name=dialogue_data.name,
            topic=dialogue_data.topic,
            author_name=dialogue_data.author_name,
            dialogue_sheet=dialogue_data.dialogue_sheet,
            dialogue_json=parsed_json,
            intervention_categories=dialogue_data.intervention_categories,
            relevance_description=dialogue_data.relevance_description,
            is_finalized=dialogue_data.is_finalized,
            reviewed_status=dialogue_data.reviewed_status,
            date_of_most_recent_review=date_of_review,
            review_comments=dialogue_data.review_comments,
            project_assistant_making_edits=dialogue_data.project_assistant_making_edits,
            due_date_for_edits=due_date,
            changes_made=dialogue_data.changes_made,
            second_review=dialogue_data.second_review,
            production_status=dialogue_data.production_status,
            notes=dialogue_data.notes
        )
        
        try:
            db.add(dialogue)
            db.commit()
            db.refresh(dialogue)
            return dialogue
        except IntegrityError as e:
            db.rollback()
            raise ValueError(f"Database integrity error: {str(e)}")
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to save dialogue to database: {str(e)}")
    
    @staticmethod
    def get_dialogue(dialogue_id: str, db: Session) -> Optional[Dialogue]:
        """Get a dialogue by ID"""
        try:
            dialogue_uuid = uuid.UUID(dialogue_id)
            return db.query(Dialogue).filter(Dialogue.dialogue_id == dialogue_uuid).first()
        except ValueError:
            return None
    
    @staticmethod
    def get_all_dialogues(
        db: Session,
        topic: Optional[str] = None,
        production_status: Optional[str] = None,
        limit: Optional[int] = 100,
        offset: int = 0
    ) -> List[Dialogue]:
        """
        Get all dialogues with optional filters
        
        Args:
            db: Database session
            topic: Filter by intervention topic
            production_status: Filter by production status
            limit: Maximum number of results (None for no limit)
            offset: Number of results to skip
        """
        query = db.query(Dialogue)
        
        if topic:
            query = query.filter(Dialogue.topic == topic)
        if production_status:
            query = query.filter(Dialogue.production_status == production_status)
        
        # Order by updated_at descending (most recently updated first)
        # If updated_at is null, fall back to created_at
        query = query.order_by(Dialogue.updated_at.desc().nullslast(), Dialogue.created_at.desc())
        
        if limit is not None:
            query = query.limit(limit)
        
        return query.offset(offset).all()
    
    @staticmethod
    def get_dialogues_count(
        db: Session,
        topic: Optional[str] = None,
        production_status: Optional[str] = None,
    ) -> int:
        """
        Get total count of dialogues matching filters
        
        Args:
            db: Database session
            topic: Filter by intervention topic
            production_status: Filter by production status
            
        Returns:
            Total count of matching dialogues
        """
        query = db.query(Dialogue)
        
        if topic:
            query = query.filter(Dialogue.topic == topic)
        if production_status:
            query = query.filter(Dialogue.production_status == production_status)
        
        return query.count()
    
    @staticmethod
    async def update_dialogue(
        dialogue_id: str,
        dialogue_data: DialogueCreate,
        db: Session,
        user_context: Optional[Dict] = None,
        changes_summary: Optional[str] = None
    ) -> Optional[Dialogue]:
        """
        Update an existing dialogue
        
        Args:
            dialogue_id: UUID of dialogue to update
            dialogue_data: New dialogue data
            db: Database session
            user_context: Optional dict with 'firebase_uid' and 'email' for edit logging
            changes_summary: Optional custom summary for the edit log (auto-generated if not provided)
        """
        dialogue = DialogueService.get_dialogue(dialogue_id, db)
        if not dialogue:
            return None
        
        # Capture old dialogue_json for edit logging
        # Use deepcopy to avoid shallow copy issues where both variables reference the same object
        old_dialogue_json = copy.deepcopy(dialogue.dialogue_json) if dialogue.dialogue_json else None
        new_dialogue_json = old_dialogue_json  # Default to no change
        
        # Re-parse the CSV if it changed
        if dialogue_data.dialogue_sheet != dialogue.dialogue_sheet:
            try:
                parsed_json = await parse_dialogue_data(dialogue_data.dialogue_sheet)
                dialogue.dialogue_json = parsed_json
                new_dialogue_json = parsed_json
            except Exception as e:
                raise Exception(f"Failed to parse updated dialogue CSV: {str(e)}")
        # If dialogue_json is provided directly (from frontend edits), use it
        elif dialogue_data.dialogue_json:
            try:
                # Parse the stringified JSON from the frontend
                dialogue.dialogue_json = json.loads(dialogue_data.dialogue_json)
                new_dialogue_json = dialogue.dialogue_json
            except Exception as e:
                raise Exception(f"Failed to parse dialogue_json: {str(e)}")
        
        # Update all fields
        dialogue.name = dialogue_data.name
        dialogue.topic = dialogue_data.topic
        dialogue.author_name = dialogue_data.author_name
        dialogue.dialogue_sheet = dialogue_data.dialogue_sheet
        dialogue.intervention_categories = dialogue_data.intervention_categories
        dialogue.relevance_description = dialogue_data.relevance_description
        dialogue.is_finalized = dialogue_data.is_finalized
        dialogue.reviewed_status = dialogue_data.reviewed_status
        dialogue.review_comments = dialogue_data.review_comments
        dialogue.project_assistant_making_edits = dialogue_data.project_assistant_making_edits
        dialogue.changes_made = dialogue_data.changes_made
        dialogue.second_review = dialogue_data.second_review
        dialogue.production_status = dialogue_data.production_status
        dialogue.notes = dialogue_data.notes
        
        # Update dates if provided
        if dialogue_data.date_of_most_recent_review:
            try:
                dialogue.date_of_most_recent_review = datetime.fromisoformat(dialogue_data.date_of_most_recent_review).date()
            except:
                pass
        
        if dialogue_data.due_date_for_edits:
            try:
                dialogue.due_date_for_edits = datetime.fromisoformat(dialogue_data.due_date_for_edits).date()
            except:
                pass
        
        # Set updated_at timestamp
        dialogue.updated_at = datetime.now(timezone.utc)
        
        try:
            db.commit()
            db.refresh(dialogue)
            
            # Log the edit if dialogue_json changed and user_context is provided
            # Note: Logging happens in a separate transaction AFTER dialogue commit
            # This ensures dialogue updates always succeed even if logging fails
            # Trade-off: Audit log may be incomplete if logging fails (not atomic)
            if user_context:
                old_json_str = json.dumps(old_dialogue_json, sort_keys=True) if old_dialogue_json else None
                new_json_str = json.dumps(new_dialogue_json, sort_keys=True) if new_dialogue_json else None
                
                if old_json_str != new_json_str:
                    try:
                        EditLogService.log_dialogue_edit(
                            db=db,
                            dialogue_id=str(dialogue_id),
                            user_uid=user_context.get('firebase_uid', 'unknown'),
                            user_email=user_context.get('email'),
                            action='update',
                            old_dialogue_json=old_dialogue_json,
                            new_dialogue_json=new_dialogue_json,
                            changes_summary=changes_summary  # Pass through custom summary if provided
                        )
                        # Commit the log entry in a separate transaction
                        db.commit()
                    except Exception as log_error:
                        # Log failure doesn't affect dialogue (already committed above)
                        # Rollback to clean up the failed log transaction and reset session state
                        db.rollback()
                        print(f"Warning: Failed to log edit: {str(log_error)}")
            
            return dialogue
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to update dialogue: {str(e)}")
    
    @staticmethod
    def delete_dialogue(dialogue_id: str, db: Session) -> bool:
        """Delete a dialogue by ID"""
        dialogue = DialogueService.get_dialogue(dialogue_id, db)
        if not dialogue:
            return False
        
        try:
            db.delete(dialogue)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to delete dialogue: {str(e)}")
