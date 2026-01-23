from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Dict, Optional, Union
from app.models.dialogue_review import DialogueReview
import uuid


class DialogueReviewService:
    """Service for managing dialogue reviews"""
    
    @staticmethod
    def create_review(
        db: Session,
        dialogue_id: str,
        reviewer_user_id: str,
        reviewer_name: str,
        reviewer_email: str,
        star_rating: int,
        review_text: str
    ) -> DialogueReview:
        """
        Create a new review for a dialogue.
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue
            reviewer_user_id: Firebase UID of the reviewer
            reviewer_name: Name of the reviewer
            reviewer_email: Email of the reviewer
            star_rating: Rating from 1-5
            review_text: Review comment text
            
        Returns:
            Created DialogueReview instance
        """
        # Validate star rating
        if star_rating < 1 or star_rating > 5:
            raise ValueError("Star rating must be between 1 and 5")
        
        # Validate review text
        if not review_text or not review_text.strip():
            raise ValueError("Review text cannot be empty")
        
        review = DialogueReview(
            dialogue_id=uuid.UUID(dialogue_id),
            reviewer_user_id=reviewer_user_id,
            reviewer_name=reviewer_name,
            reviewer_email=reviewer_email,
            star_rating=star_rating,
            review_text=review_text.strip()
        )
        
        db.add(review)
        db.commit()
        db.refresh(review)
        
        return review
    
    @staticmethod
    def get_reviews_by_dialogue(db: Session, dialogue_id: str) -> List[DialogueReview]:
        """
        Get all reviews for a dialogue, ordered by creation date (newest first).
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue
            
        Returns:
            List of DialogueReview instances
        """
        return db.query(DialogueReview).filter(
            DialogueReview.dialogue_id == uuid.UUID(dialogue_id)
        ).order_by(DialogueReview.created_at.desc()).all()
    
    @staticmethod
    def get_review_stats(db: Session, dialogue_id: str) -> Dict[str, Union[int, Optional[float]]]:
        """
        Get review statistics for a dialogue.
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue
            
        Returns:
            Dictionary with 'count' (int) and 'average' (Optional[float]) keys
        """
        result = db.query(
            func.count(DialogueReview.id).label('count'),
            func.avg(DialogueReview.star_rating).label('average')
        ).filter(
            DialogueReview.dialogue_id == uuid.UUID(dialogue_id)
        ).first()
        
        count = result.count if result else 0
        average = float(result.average) if result and result.average else None
        
        return {
            'count': count,
            'average': round(average, 1) if average is not None else None
        }
    
    @staticmethod
    def get_review_by_id(db: Session, review_id: str) -> Optional[DialogueReview]:
        """
        Get a single review by its ID.
        
        Args:
            db: Database session
            review_id: UUID of the review
            
        Returns:
            DialogueReview instance or None if not found
        """
        return db.query(DialogueReview).filter(
            DialogueReview.id == uuid.UUID(review_id)
        ).first()
    
    @staticmethod
    def delete_review(db: Session, review_id: str) -> bool:
        """
        Delete a review by its ID.
        
        Args:
            db: Database session
            review_id: UUID of the review
            
        Returns:
            True if deleted, False if not found
        """
        try:
            review = db.query(DialogueReview).filter(
                DialogueReview.id == uuid.UUID(review_id)
            ).first()
            
            if not review:
                return False
            
            db.delete(review)
            db.commit()
            return True
        except ValueError:
            # Invalid UUID format
            return False
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to delete review: {str(e)}")
