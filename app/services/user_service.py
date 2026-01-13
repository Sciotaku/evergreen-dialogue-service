"""
User Service - Business logic for user operations
"""

DEFAULT_ROLE = 'collaborator'  # Default role, must change to 'student' once all colaborators are logged in.

from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List
from app.models.user import User
from app.classes.users import UserCreate, UserUpdate


class UserService:
    """Service class for user-related operations"""
    
    @staticmethod
    def get_user_by_uid(db: Session, firebase_uid: str) -> Optional[User]:
        """Get user by Firebase UID"""
        return db.query(User).filter(User.firebase_uid == firebase_uid).first()
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Get user by email"""
        return db.query(User).filter(User.email == email).first()
    
    @staticmethod
    def create_user(db: Session, user_data: UserCreate) -> User:
        """Create a new user in the database."""
        # Check if user already exists
        existing_user = UserService.get_user_by_uid(db, user_data.firebase_uid)
        if existing_user:
            raise ValueError(f"User with UID {user_data.firebase_uid} already exists")
        
        existing_email = UserService.get_user_by_email(db, user_data.email)
        if existing_email:
            raise ValueError(f"User with email {user_data.email} already exists")
        
        # Create new user
        db_user = User(
            firebase_uid=user_data.firebase_uid,
            email=user_data.email,
            name=user_data.name,
            picture=user_data.picture,
            role=DEFAULT_ROLE,  # Default role
            last_login=datetime.utcnow()
        )
        
        try:
            db.add(db_user)
            db.commit()
            db.refresh(db_user)
            return db_user
        except Exception as e:
            db.rollback()
            raise
    
    @staticmethod
    def get_or_create_user(db: Session, user_data: UserCreate) -> tuple[User, bool]:
        """Get existing user or create new one. Returns (user, is_new)."""
        # Try to get existing user
        user = UserService.get_user_by_uid(db, user_data.firebase_uid)
        
        if user:
            # Update last login and profile info
            user.last_login = datetime.utcnow()
            if user_data.name and user_data.name != user.name:
                user.name = user_data.name
            if user_data.picture and user_data.picture != user.picture:
                user.picture = user_data.picture
            
            user.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(user)
            return user, False
        else:
            # Create new user
            user = UserService.create_user(db, user_data)
            return user, True
    
    @staticmethod
    def update_user(db: Session, firebase_uid: str, user_data: UserUpdate) -> Optional[User]:
        """Update user information."""
        user = UserService.get_user_by_uid(db, firebase_uid)
        if not user:
            return None
        
        # Update fields if provided
        if user_data.name is not None:
            user.name = user_data.name
        if user_data.picture is not None:
            user.picture = user_data.picture
        
        user.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def update_user_role(db: Session, firebase_uid: str, new_role: str) -> Optional[User]:
        """Update user role (admin operation)."""
        valid_roles = ['student', 'admin', 'collaborator']
        if new_role not in valid_roles:
            raise ValueError(f"Invalid role. Must be one of: {', '.join(valid_roles)}")
        
        user = UserService.get_user_by_uid(db, firebase_uid)
        if not user:
            return None
        
        user.role = new_role
        user.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def delete_user(db: Session, firebase_uid: str) -> bool:
        """
        Delete a user from the database.
        
        Args:
            db: Database session
            firebase_uid: User's Firebase UID
            
        Returns:
            True if deleted, False if user not found
        """
        user = UserService.get_user_by_uid(db, firebase_uid)
        
        if not user:
            return False
        
        db.delete(user)
        db.commit()
        
        return True
    
    @staticmethod
    def get_all_users(
        db: Session,
        role: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[User]:
        """Get all users with optional filters."""
        query = db.query(User)
        
        if role:
            query = query.filter(User.role == role)
        
        return query.order_by(User.created_at.desc()).limit(limit).offset(offset).all()
