"""
Reviewer API Routes
Handles reviewer management operations
"""

from fastapi import APIRouter, HTTPException, Depends, status
from sqlalchemy.orm import Session
from typing import List

from app.classes.reviewers import (
    ReviewerCreate,
    ReviewerUpdate,
    ReviewerResponse
)
from app.functions.database import get_db
from app.services.reviewer_service import ReviewerService
from app.middleware.firebase_auth import get_current_user
from app.services.user_service import UserService

router = APIRouter(prefix="/reviewers", tags=["Reviewers"])


def require_admin(current_user_data: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dependency to require admin role"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.role != 'admin':
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )
    
    return user

@router.get("", response_model=List[ReviewerResponse])
async def list_all_reviewers(db: Session = Depends(get_db)):
    """
    Get all reviewers (Public endpoint - needed for MetadataForm).
    Returns list of reviewers ordered by name.
    """
    reviewers = ReviewerService.get_all_reviewers(db)
    return [ReviewerResponse.model_validate(reviewer) for reviewer in reviewers]


@router.post("", response_model=ReviewerResponse, status_code=201, dependencies=[Depends(require_admin)])
async def create_reviewer(
    reviewer_data: ReviewerCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new reviewer (Admin only).
    
    Args:
        reviewer_data: Reviewer information
        
    Returns:
        Created reviewer
    """
    try:
        reviewer = ReviewerService.create_reviewer(db, reviewer_data)
        return ReviewerResponse.model_validate(reviewer)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error creating reviewer: {e}")
        raise HTTPException(status_code=500, detail="Failed to create reviewer")


@router.get("/{reviewer_id}", response_model=ReviewerResponse)
async def get_reviewer_by_id(
    reviewer_id: int,
    db: Session = Depends(get_db)
):
    """
    Get specific reviewer by ID.
    
    Args:
        reviewer_id: Reviewer's ID
        
    Returns:
        Reviewer information
    """
    reviewer = ReviewerService.get_reviewer_by_id(db, reviewer_id)
    
    if not reviewer:
        raise HTTPException(status_code=404, detail="Reviewer not found")
    
    return ReviewerResponse.model_validate(reviewer)


@router.put("/{reviewer_id}", response_model=ReviewerResponse, dependencies=[Depends(require_admin)])
async def update_reviewer(
    reviewer_id: int,
    reviewer_data: ReviewerUpdate,
    db: Session = Depends(get_db)
):
    """
    Update reviewer information (Admin only).
    
    Args:
        reviewer_id: Reviewer's ID
        reviewer_data: Updated reviewer information
        
    Returns:
        Updated reviewer
    """
    try:
        updated_reviewer = ReviewerService.update_reviewer(db, reviewer_id, reviewer_data)
        if not updated_reviewer:
            raise HTTPException(status_code=404, detail="Reviewer not found")
        return ReviewerResponse.model_validate(updated_reviewer)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error updating reviewer: {e}")
        raise HTTPException(status_code=500, detail="Failed to update reviewer")


@router.delete("/{reviewer_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_reviewer(
    reviewer_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a reviewer (Admin only).
    
    Args:
        reviewer_id: Reviewer's ID
        
    Returns:
        204 No Content on success
    """
    deleted = ReviewerService.delete_reviewer(db, reviewer_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Reviewer not found")
    
    return None
