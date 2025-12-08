"""
User Database Model
Stores authenticated user information from Firebase
"""

from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.sql import func
from app.functions.database import Base


class User(Base):
    """
    User model for authenticated users.
    Scalable design - add new columns as needed.
    """
    __tablename__ = "users"
    
    # Primary key
    firebase_uid = Column(String, primary_key=True, index=True)
    
    # User information
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    picture = Column(String, nullable=True)
    
    # Role: 'student', 'admin', 'collaborator'
    role = Column(String, default='student', nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True))
    
    def __repr__(self):
        return f"<User(firebase_uid={self.firebase_uid}, email={self.email}, role={self.role})>"
