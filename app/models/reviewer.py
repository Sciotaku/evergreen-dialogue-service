"""
Reviewer Database Model
Stores the list of reviewers that can be assigned to dialogues
"""

from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.functions.database import Base


class Reviewer(Base):
    """
    Reviewer model for managing dialogue reviewers.
    Admins can add/remove reviewers through the team management interface.
    """
    __tablename__ = "reviewers"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Reviewer information
    name = Column(String, unique=True, nullable=False, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<Reviewer(id={self.id}, name={self.name})>"
