"""
User API Routes
Handles user registration, authentication, and profile management
"""

import os
from fastapi import APIRouter, HTTPException, Depends, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.classes.users import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserRoleUpdate,
    AuthResponse
)
from app.functions.database import get_db
from app.services.user_service import UserService
from app.middleware.firebase_auth import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
async def register_or_login(
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Register new user or login existing user after Firebase authentication.
    Call this immediately after successful Google Sign-In.
    Only allows Dartmouth email addresses (@dartmouth.edu) or whitelisted accounts in SERVICE_ACCOUNT_WHITELIST.
    """
    try:
        bypass_domain_restriction = os.getenv("BYPASS_DOMAIN_RESTRICTION", "false").lower() == "true"

        # Whitelist for service accounts (comma-separated)
        service_account_whitelist = [
            x.strip()
            for x in os.getenv("SERVICE_ACCOUNT_WHITELIST", "").split(",")
            if x.strip()
        ]

        email = (current_user_data.get("email") or "").strip()
        if not email:
            raise HTTPException(status_code=401, detail="Missing email in auth token")

        # Check if email is whitelisted service account
        is_service_account = email in service_account_whitelist

        # Enforce Dartmouth email domain (unless service account or bypass enabled)
        if not bypass_domain_restriction and not is_service_account:
            if not email.lower().endswith("@dartmouth.edu"):
                raise HTTPException(
                    status_code=403,
                    detail="Access restricted to Dartmouth email addresses (@dartmouth.edu)",
                )

        if bypass_domain_restriction:
            print("WARNING: Bypassing email domain restriction for user registration/login.")

        user_data = UserCreate(
            firebase_uid=current_user_data.get("firebase_uid"),
            email=email,
            name=current_user_data.get("name"),
            picture=current_user_data.get("picture"),
        )

        user, is_new = UserService.get_or_create_user(db, user_data)

        # Auto-promote service accounts to admin
        if is_service_account and user.role != "admin":
            print(f"Auto-promoting service account {email} to admin role")
            UserService.update_user_role(db, user.firebase_uid, "admin")

        message = "Welcome! Your account has been created." if is_new else "Welcome back!"

        return AuthResponse(
            user=UserResponse.model_validate(user),
            is_new_user=is_new,
            message=message,
        )

    except HTTPException:
        # IMPORTANT: keep original status codes like 403
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error during registration/login: {e}")
        raise HTTPException(status_code=500, detail="Failed to process authentication")


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current authenticated user's profile.
    
    Headers:
        Authorization: Bearer <firebase_id_token>
        
    Returns:
        Current user's profile information
    """
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User profile not found. Please register first."
        )
    
    return UserResponse.model_validate(user)


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_update: UserUpdate,
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update current user's profile information.
    
    Headers:
        Authorization: Bearer <firebase_id_token>
        
    Body:
        {
            "name": "New Name",
            "picture": "https://..."
        }
        
    Returns:
        Updated user profile
    """
    updated_user = UserService.update_user(
        db,
        current_user_data['firebase_uid'],
        user_update
    )
    
    if not updated_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse.model_validate(updated_user)


@router.delete("/me", status_code=204)
async def delete_current_user(
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete current user's account.
    
    Headers:
        Authorization: Bearer <firebase_id_token>
        
    Returns:
        204 No Content on success
    """
    deleted = UserService.delete_user(db, current_user_data['firebase_uid'])
    
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found")
    
    return None


# ============================================================================
# ADMIN ENDPOINTS - Require admin role
# ============================================================================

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


@router.get("", response_model=List[UserResponse], dependencies=[Depends(require_admin)])
async def list_all_users(
    role: Optional[str] = Query(None, description="Filter by role"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """List all users (Admin only)."""
    users = UserService.get_all_users(
        db=db,
        role=role,
        limit=limit,
        offset=offset
    )
    return [UserResponse.model_validate(user) for user in users]


@router.get("/{firebase_uid}", response_model=UserResponse, dependencies=[Depends(require_admin)])
async def get_user_by_id(
    firebase_uid: str,
    db: Session = Depends(get_db)
):
    """
    Get specific user by Firebase UID (Admin only).
    
    Args:
        firebase_uid: User's Firebase UID
        
    Returns:
        User profile
    """
    user = UserService.get_user_by_uid(db, firebase_uid)
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse.model_validate(user)


@router.put("/{firebase_uid}/role", response_model=UserResponse, dependencies=[Depends(require_admin)])
async def update_user_role(
    firebase_uid: str,
    role_update: UserRoleUpdate,
    db: Session = Depends(get_db)
):
    """Update user's role (Admin only). Roles: viewer, admin, editor."""
    try:
        updated_user = UserService.update_user_role(db, firebase_uid, role_update.role)
        if not updated_user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserResponse.model_validate(updated_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{firebase_uid}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_user_by_id(
    firebase_uid: str,
    db: Session = Depends(get_db)
):
    """
    Delete a user by Firebase UID (Admin only).
    
    Args:
        firebase_uid: User's Firebase UID
        
    Returns:
        204 No Content on success
    """
    deleted = UserService.delete_user(db, firebase_uid)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found")
    
    return None


@router.get("/search/by-email", response_model=UserResponse, dependencies=[Depends(require_admin)])
async def search_user_by_email(
    email: str = Query(..., description="Email to search for"),
    db: Session = Depends(get_db)
):
    """
    Search for a user by email address (Admin only).
    Useful for finding users to promote to admin or editor roles.
    
    Args:
        email: Email address to search for
        
    Returns:
        User profile if found
        
    Raises:
        404: User with this email not found
    """
    user = UserService.get_user_by_email(db, email.lower())
    
    if not user:
        raise HTTPException(
            status_code=404, 
            detail=f"No user found with email: {email}. User must sign in at least once before being promoted."
        )
    
    return UserResponse.model_validate(user)
