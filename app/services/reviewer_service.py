"""
Reviewer Service - Business logic for reviewer operations
"""

from sqlalchemy.orm import Session
from typing import List, Optional
from app.models.reviewer import Reviewer
from app.classes.reviewers import ReviewerCreate, ReviewerUpdate


class ReviewerService:
    """Service class for reviewer-related operations"""
    
    @staticmethod
    def get_reviewer_by_id(db: Session, reviewer_id: int) -> Optional[Reviewer]:
        """Get reviewer by ID"""
        return db.query(Reviewer).filter(Reviewer.id == reviewer_id).first()
    
    @staticmethod
    def get_reviewer_by_name(db: Session, name: str) -> Optional[Reviewer]:
        """Get reviewer by name"""
        return db.query(Reviewer).filter(Reviewer.name == name).first()
    
    @staticmethod
    def get_all_reviewers(db: Session) -> List[Reviewer]:
        """Get all reviewers ordered by name"""
        return db.query(Reviewer).order_by(Reviewer.name).all()
    
    @staticmethod
    def create_reviewer(db: Session, reviewer_data: ReviewerCreate) -> Reviewer:
        """Create a new reviewer"""
        # Check if reviewer with this name already exists
        existing_reviewer = ReviewerService.get_reviewer_by_name(db, reviewer_data.name)
        if existing_reviewer:
            raise ValueError(f"Reviewer with name '{reviewer_data.name}' already exists")
        
        # Create new reviewer
        db_reviewer = Reviewer(
            name=reviewer_data.name
        )
        
        db.add(db_reviewer)
        db.commit()
        db.refresh(db_reviewer)
        
        return db_reviewer
    
    @staticmethod
    def update_reviewer(db: Session, reviewer_id: int, reviewer_data: ReviewerUpdate) -> Optional[Reviewer]:
        """Update reviewer information"""
        reviewer = ReviewerService.get_reviewer_by_id(db, reviewer_id)
        if not reviewer:
            return None
        
        # Check if new name conflicts with existing reviewer
        existing_reviewer = ReviewerService.get_reviewer_by_name(db, reviewer_data.name)
        if existing_reviewer and existing_reviewer.id != reviewer_id:
            raise ValueError(f"Reviewer with name '{reviewer_data.name}' already exists")
        
        reviewer.name = reviewer_data.name
        db.commit()
        db.refresh(reviewer)
        return reviewer
    
    @staticmethod
    def delete_reviewer(db: Session, reviewer_id: int) -> bool:
        """
        Delete a reviewer from the database.
        
        Args:
            db: Database session
            reviewer_id: Reviewer's ID
            
        Returns:
            True if deleted, False if reviewer not found
        """
        reviewer = ReviewerService.get_reviewer_by_id(db, reviewer_id)
        
        if not reviewer:
            return False
        
        db.delete(reviewer)
        db.commit()
        
        return True
    
    @staticmethod
    def initialize_default_reviewers(db: Session) -> None:
        """Initialize default reviewers if none exist"""
        existing_reviewers = ReviewerService.get_all_reviewers(db)
        
        if not existing_reviewers:
            default_reviewers = ['Anastasia', 'Benji', 'Crystal', 'Ami']
            
            for name in default_reviewers:
                reviewer = Reviewer(name=name)
                db.add(reviewer)
            
            db.commit()
            print(f"✅ Initialized {len(default_reviewers)} default reviewers")
