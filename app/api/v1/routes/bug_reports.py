"""
Bug Report API Routes
Handles bug report submission and management
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.classes.bug_reports import (
    BugReportCreate,
    BugReportUpdate,
    BugReportResponse,
    BugReportStatus,
    BugReportPriority
)
from app.functions.database import get_db
from app.services.bug_report_service import BugReportService
from app.middleware.firebase_auth import get_current_user
from app.services.user_service import UserService

router = APIRouter(prefix="/bug-reports", tags=["Bug Reports"])


def _to_bug_report_response(bug_report) -> BugReportResponse:
    """
    Helper function to convert a BugReport model to BugReportResponse.
    
    Args:
        bug_report: BugReport model instance
        
    Returns:
        BugReportResponse object
    """
    return BugReportResponse(
        id=str(bug_report.id),
        reporter_uid=bug_report.reporter_uid,
        reporter_name=bug_report.reporter_name,
        reporter_email=bug_report.reporter_email,
        title=bug_report.title,
        description=bug_report.description,
        steps_to_reproduce=bug_report.steps_to_reproduce,
        priority=bug_report.priority,
        status=bug_report.status,
        browser_info=bug_report.browser_info,
        page_url=bug_report.page_url,
        admin_notes=bug_report.admin_notes,
        created_at=bug_report.created_at,
        updated_at=bug_report.updated_at
    )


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


@router.post("", response_model=BugReportResponse, status_code=201)
async def create_bug_report(
    data: BugReportCreate,
    current_user_data: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new bug report (any authenticated user).

    Args:
        data: Bug report information

    Returns:
        Created bug report
    """
    try:
        # Get user info from database for name and email
        user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        bug_report = BugReportService.create_bug_report(
            db=db,
            reporter_uid=current_user_data['firebase_uid'],
            reporter_name=user.name or user.email,
            reporter_email=user.email,
            data=data
        )

        return _to_bug_report_response(bug_report)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error creating bug report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create bug report: {str(e)}")


@router.get("", response_model=List[BugReportResponse], dependencies=[Depends(require_admin)])
async def list_bug_reports(
    status: Optional[BugReportStatus] = Query(None, description="Filter by status"),
    priority: Optional[BugReportPriority] = Query(None, description="Filter by priority"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db)
):
    """
    Get all bug reports (admin only).

    Args:
        status: Optional status filter
        priority: Optional priority filter
        limit: Maximum number of results
        offset: Pagination offset

    Returns:
        List of bug reports
    """
    bug_reports = BugReportService.get_all_bug_reports(
        db=db,
        status=status,
        priority=priority,
        limit=limit,
        offset=offset
    )

    return [_to_bug_report_response(report) for report in bug_reports]


@router.get("/{report_id}", response_model=BugReportResponse, dependencies=[Depends(require_admin)])
async def get_bug_report(
    report_id: str,
    db: Session = Depends(get_db)
):
    """
    Get a specific bug report by ID (admin only).

    Args:
        report_id: Bug report UUID

    Returns:
        Bug report details
    """
    bug_report = BugReportService.get_bug_report_by_id(db, report_id)

    if not bug_report:
        raise HTTPException(status_code=404, detail="Bug report not found")

    return _to_bug_report_response(bug_report)


@router.put("/{report_id}", response_model=BugReportResponse, dependencies=[Depends(require_admin)])
async def update_bug_report(
    report_id: str,
    data: BugReportUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a bug report (admin only).

    Args:
        report_id: Bug report UUID
        data: Update data (status, priority, admin_notes)

    Returns:
        Updated bug report
    """
    try:
        bug_report = BugReportService.update_bug_report(db, report_id, data)

        if not bug_report:
            raise HTTPException(status_code=404, detail="Bug report not found")

        return _to_bug_report_response(bug_report)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error updating bug report {report_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update bug report {report_id}: {str(e)}")


@router.delete("/{report_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_bug_report(
    report_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete a bug report (admin only).

    Args:
        report_id: Bug report UUID

    Returns:
        204 No Content on success
    """
    deleted = BugReportService.delete_bug_report(db, report_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Bug report not found")

    return None
