from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
from app.functions.database import Base
import uuid


class DialogueReview(Base):
    """Database model for storing dialogue reviews"""
    __tablename__ = "dialogue_reviews"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dialogue_id = Column(UUID(as_uuid=True), ForeignKey("dialogues.dialogue_id", ondelete="CASCADE"), nullable=False)
    
    # Reviewer information
    reviewer_user_id = Column(String(255), nullable=False)  # Firebase UID
    reviewer_name = Column(String(255), nullable=False)
    reviewer_email = Column(String(255), nullable=False)
    
    # Review content
    star_rating = Column(Integer, nullable=False)  # 1-5 stars
    review_text = Column(Text, nullable=False)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Add CHECK constraint to enforce 1-5 star rating range
    __table_args__ = (
        CheckConstraint('star_rating >= 1 AND star_rating <= 5', name='valid_star_rating'),
    )
    
    def __repr__(self):
        return f"<DialogueReview(id={self.id}, dialogue_id={self.dialogue_id}, rating={self.star_rating})>"
