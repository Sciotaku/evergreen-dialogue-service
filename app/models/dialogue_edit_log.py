from sqlalchemy import Column, String, DateTime, Text, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.functions.database import Base
import uuid


class DialogueEditLog(Base):
    """
    Database model for tracking dialogue edit history.
    This table logs changes to dialogue_json for audit purposes.
    
    Note on storage: Full JSON snapshots are stored for both old and new values
    to maintain complete audit history. This trades storage space for data integrity
    and simplifies retrieval. Consider implementing archival strategies for older logs
    if storage becomes a concern.
    """
    __tablename__ = "dialogue_edit_logs"
    
    # Primary key
    log_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Reference to the dialogue with foreign key constraint
    # ON DELETE CASCADE ensures logs are automatically cleaned up when dialogue is deleted
    dialogue_id = Column(
        UUID(as_uuid=True), 
        ForeignKey('dialogues.dialogue_id', ondelete='CASCADE'),
        nullable=False, 
        index=True
    )
    
    # User who made the edit
    # Firebase UIDs are typically 28 characters, VARCHAR(128) provides safe headroom
    user_uid = Column(String(128), nullable=False)
    user_email = Column(String(255))  # Standard email length limit
    
    # Change details
    action = Column(String(50), nullable=False)  # 'update', 'create', etc.
    changes_summary = Column(Text)  # Brief description of what changed
    
    # Old and new values (for dialogue_json only)
    old_dialogue_json = Column(JSON)  # Previous dialogue_json value
    new_dialogue_json = Column(JSON)  # New dialogue_json value
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    def __repr__(self):
        return f"<DialogueEditLog(dialogue_id={self.dialogue_id}, user={self.user_email}, action={self.action})>"
