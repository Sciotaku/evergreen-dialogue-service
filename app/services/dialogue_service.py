from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
import uuid

from app.models.dialogue import Dialogue
from app.classes.dialogues import DialogueCreate, DialogueResponse
from app.functions.dialogue_parser import parse_dialogue_data


class DialogueService:
    """Service for managing dialogue database operations"""
    
    @staticmethod
    async def create_dialogue(dialogue_data: DialogueCreate, db: Session) -> Dialogue:
        """
        Create a new dialogue by parsing the CSV and storing it in the database.
        
        Args:
            dialogue_data: Dialogue metadata and raw CSV content
            db: Database session
            
        Returns:
            Created Dialogue object
            
        Raises:
            ValueError: If dialogue_id already exists or parsing fails
            Exception: For other database or parsing errors
        """
        # Check if dialogue_id already exists
        existing = db.query(Dialogue).filter(
            Dialogue.dialogue_id == uuid.UUID(dialogue_data.dialogue_id)
        ).first()
        
        if existing:
            raise ValueError(f"Dialogue with ID {dialogue_data.dialogue_id} already exists")
        
        # Parse the dialogue CSV to JSON
        try:
            parsed_json = await parse_dialogue_data(dialogue_data.dialogue_sheet)
        except Exception as e:
            raise Exception(f"Failed to parse dialogue CSV: {str(e)}")
        
        # Convert date strings to date objects
        date_added = None
        if dialogue_data.date_added:
            try:
                date_added = datetime.fromisoformat(dialogue_data.date_added).date()
            except:
                pass
        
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
            dialogue_id=uuid.UUID(dialogue_data.dialogue_id),
            name=dialogue_data.name,
            week=dialogue_data.week,
            team=dialogue_data.team,
            topic=dialogue_data.topic,
            author_name=dialogue_data.author_name,
            dialogue_sheet=dialogue_data.dialogue_sheet,
            tab_name=dialogue_data.tab_name,
            dialogue_json=parsed_json,
            date_added=date_added,
            meets_basic_requirements=dialogue_data.meets_basic_requirements,
            reviewed_status=dialogue_data.reviewed_status,
            basic_reviewer=dialogue_data.basic_reviewer,
            advanced_reviewer=dialogue_data.advanced_reviewer,
            date_of_most_recent_review=date_of_review,
            review_comments=dialogue_data.review_comments,
            project_assistant_making_edits=dialogue_data.project_assistant_making_edits,
            due_date_for_edits=due_date,
            changes_made=dialogue_data.changes_made,
            second_review=dialogue_data.second_review,
            production_status=dialogue_data.production_status,
            dialogflow_team_member=dialogue_data.dialogflow_team_member,
            notes_from_production_team=dialogue_data.notes_from_production_team,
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
        team: Optional[str] = None,
        production_status: Optional[str] = None,
        limit: Optional[int] = 100,
        offset: int = 0
    ) -> List[Dialogue]:
        """
        Get all dialogues with optional filters
        
        Args:
            db: Database session
            topic: Filter by intervention topic
            team: Filter by team
            production_status: Filter by production status
            limit: Maximum number of results (None for no limit)
            offset: Number of results to skip
        """
        query = db.query(Dialogue)
        
        if topic:
            query = query.filter(Dialogue.topic == topic)
        if team:
            query = query.filter(Dialogue.team == team)
        if production_status:
            query = query.filter(Dialogue.production_status == production_status)
        
        if limit is not None:
            query = query.limit(limit)
        
        return query.offset(offset).all()
    
    @staticmethod
    def get_dialogues_count(
        db: Session,
        topic: Optional[str] = None,
        team: Optional[str] = None,
        production_status: Optional[str] = None,
    ) -> int:
        """
        Get total count of dialogues matching filters
        
        Args:
            db: Database session
            topic: Filter by intervention topic
            team: Filter by team
            production_status: Filter by production status
            
        Returns:
            Total count of matching dialogues
        """
        query = db.query(Dialogue)
        
        if topic:
            query = query.filter(Dialogue.topic == topic)
        if team:
            query = query.filter(Dialogue.team == team)
        if production_status:
            query = query.filter(Dialogue.production_status == production_status)
        
        return query.count()
    
    @staticmethod
    async def update_dialogue(
        dialogue_id: str,
        dialogue_data: DialogueCreate,
        db: Session
    ) -> Optional[Dialogue]:
        """
        Update an existing dialogue
        
        Args:
            dialogue_id: UUID of dialogue to update
            dialogue_data: New dialogue data
            db: Database session
        """
        dialogue = DialogueService.get_dialogue(dialogue_id, db)
        if not dialogue:
            return None
        
        # Re-parse the CSV if it changed
        if dialogue_data.dialogue_sheet != dialogue.dialogue_sheet:
            try:
                parsed_json = await parse_dialogue_data(dialogue_data.dialogue_sheet)
                dialogue.dialogue_json = parsed_json
            except Exception as e:
                raise Exception(f"Failed to parse updated dialogue CSV: {str(e)}")
        # If dialogue_json is provided directly (from frontend edits), use it
        elif dialogue_data.dialogue_json:
            try:
                import json
                # Parse the stringified JSON from the frontend
                dialogue.dialogue_json = json.loads(dialogue_data.dialogue_json)
            except Exception as e:
                raise Exception(f"Failed to parse dialogue_json: {str(e)}")
        
        # Update all fields
        dialogue.name = dialogue_data.name
        dialogue.week = dialogue_data.week
        dialogue.team = dialogue_data.team
        dialogue.topic = dialogue_data.topic
        dialogue.author_name = dialogue_data.author_name
        dialogue.dialogue_sheet = dialogue_data.dialogue_sheet
        dialogue.tab_name = dialogue_data.tab_name
        dialogue.meets_basic_requirements = dialogue_data.meets_basic_requirements
        dialogue.reviewed_status = dialogue_data.reviewed_status
        dialogue.basic_reviewer = dialogue_data.basic_reviewer
        dialogue.advanced_reviewer = dialogue_data.advanced_reviewer
        dialogue.review_comments = dialogue_data.review_comments
        dialogue.project_assistant_making_edits = dialogue_data.project_assistant_making_edits
        dialogue.changes_made = dialogue_data.changes_made
        dialogue.second_review = dialogue_data.second_review
        dialogue.production_status = dialogue_data.production_status
        dialogue.dialogflow_team_member = dialogue_data.dialogflow_team_member
        dialogue.notes_from_production_team = dialogue_data.notes_from_production_team
        dialogue.notes = dialogue_data.notes
        
        # Update dates if provided
        if dialogue_data.date_added:
            try:
                dialogue.date_added = datetime.fromisoformat(dialogue_data.date_added).date()
            except:
                pass
        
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
        
        try:
            db.commit()
            db.refresh(dialogue)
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
