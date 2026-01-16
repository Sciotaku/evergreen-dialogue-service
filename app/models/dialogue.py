from sqlalchemy import Column, String, Boolean, Date, Text, JSON, Integer, DateTime
from sqlalchemy.sql import func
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
    topic = Column(String)  # Intervention Topic
    author_name = Column(String)  # Project Assistant
    
    # Dialogue content
    dialogue_sheet = Column(Text)  # Original CSV string (from Dialogue Sheet link content)
    dialogue_json = Column(JSON)  # Parsed dialogue structure
    
    # Intervention metadata for AI serving
    intervention_categories = Column(JSON)  # Array of category tags for categorizing interventions
    relevance_description = Column(Text)  # Description of when this intervention is relevant
    
    # Review and approval workflow
    is_finalized = Column(String)  # "Yes", "No" - replaces meets_basic_requirements
    reviewed_status = Column(String)  # "Yes (1)", "Needs Review", etc.
    date_of_most_recent_review = Column(Date)  # Date of Most Recent Review
    review_comments = Column(Text)  # Review Comments
    
    # Edit tracking
    project_assistant_making_edits = Column(String)  # Project Assistant Making Edits
    due_date_for_edits = Column(Date)  # Due Date for Edits
    changes_made = Column(String)  # Changes Made
    second_review = Column(String)  # Second Review?
    
    # Production status - maps to your 4 statuses
    production_status = Column(String)  # "No", "In Production", "Needs to be put into production", "Changes needed by CC"
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Notes
    notes = Column(Text)  # General Notes

    def __repr__(self):
        return f"<Dialogue(id={self.dialogue_id}, name='{self.name}', topic='{self.topic}')>"
