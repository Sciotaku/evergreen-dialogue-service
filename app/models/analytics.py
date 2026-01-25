from sqlalchemy import Column, String, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.functions.database import Base
import uuid

class DialogueEvent(Base):
    """
    Tracks analytical events for dialogues, such as page views.
    Used to compute popularity and reviewer engagement.
    """
    __tablename__ = "dialogue_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # The dialogue being interacted with
    dialogue_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # The user performing the action (Firebase UID)
    user_id = Column(String, nullable=False, index=True)
    
    # Event details
    event_type = Column(String, nullable=False) # e.g., 'view_page'
    page_id = Column(String, nullable=True)     # The specific page viewed
    
    # Metadata
    metadata_json = Column(String, nullable=True) # Optional JSON string for extra data
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        # Index for efficient querying of a user's progress in a specific dialogue
        Index('idx_dialogue_user_event', 'dialogue_id', 'user_id', 'event_type'),
    )

    def __repr__(self):
        return f"<DialogueEvent(user={self.user_id}, dialogue={self.dialogue_id}, type={self.event_type})>"
