from sqlalchemy import Column, String, Boolean, Date, Text, JSON, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.functions.database import Base
import uuid


class Dialogue(Base):
    """Database model for storing dialogue metadata and content"""
    __tablename__ = "dialogues"
    
    # Core identification
    dialogue_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)  # Dialogue Name / Brief Description
    
    # Team and assignment info
    week = Column(String)  # Week column
    team = Column(String)  # Team number/name
    topic = Column(String)  # Intervention Topic
    author_name = Column(String)  # Project Assistant
    
    # Dialogue content
    dialogue_sheet = Column(Text)  # Original CSV string (from Dialogue Sheet link content)
    tab_name = Column(String)  # Tab Name (if applicable)
    dialogue_json = Column(JSON)  # Parsed dialogue structure
    
    # Dates
    date_added = Column(Date)  # Date Added
    
    # Review and approval workflow
    meets_basic_requirements = Column(String)  # "Yes", "No"
    reviewed_status = Column(String)  # "Yes (1)", "Needs Review", etc.
    basic_reviewer = Column(String)  # Basic Reviewer name
    advanced_reviewer = Column(String)  # Advanced Review (Staff) name
    date_of_most_recent_review = Column(Date)  # Date of Most Recent Review
    review_comments = Column(Text)  # Review Comments
    
    # Edit tracking
    project_assistant_making_edits = Column(String)  # Project Assistant Making Edits
    due_date_for_edits = Column(Date)  # Due Date for Edits
    changes_made = Column(String)  # Changes Made
    second_review = Column(String)  # Second Review?
    
    # Production status - maps to your 4 statuses
    production_status = Column(String)  # "No", "In Production", "Needs to be put into production", "Changes needed by CC"
    
    # DialogFlow assignment
    dialogflow_team_member = Column(String)  # DialogFlow Team Member
    
    # Notes
    notes_from_production_team = Column(Text)  # Notes From Production Team
    notes = Column(Text)  # General Notes

    def __repr__(self):
        return f"<Dialogue(id={self.dialogue_id}, name='{self.name}', topic='{self.topic}')>"
