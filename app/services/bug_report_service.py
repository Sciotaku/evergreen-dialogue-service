from sqlalchemy.orm import Session
from typing import List, Optional
from app.models.bug_report import BugReport, BugReportStatus, BugReportPriority
from app.classes.bug_reports import BugReportCreate, BugReportUpdate
import uuid


class BugReportService:
    """Service for managing bug reports"""

    @staticmethod
    def create_bug_report(
        db: Session,
        reporter_uid: str,
        reporter_name: str,
        reporter_email: str,
        data: BugReportCreate
    ) -> BugReport:
        """
        Create a new bug report.

        Args:
            db: Database session
            reporter_uid: Firebase UID of the reporter
            reporter_name: Name of the reporter
            reporter_email: Email of the reporter
            data: Bug report creation data

        Returns:
            Created BugReport instance
        """
        try:
            bug_report = BugReport(
                reporter_uid=reporter_uid,
                reporter_name=reporter_name,
                reporter_email=reporter_email,
                title=data.title,
                description=data.description,
                steps_to_reproduce=data.steps_to_reproduce,
                priority=data.priority,
                status=BugReportStatus.NEW,
                browser_info=data.browser_info,
                page_url=data.page_url
            )

            db.add(bug_report)
            db.commit()
            db.refresh(bug_report)

            return bug_report
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to create bug report: {str(e)}")

    @staticmethod
    def get_all_bug_reports(
        db: Session,
        status: Optional[BugReportStatus] = None,
        priority: Optional[BugReportPriority] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[BugReport]:
        """
        Get all bug reports with optional filtering.

        Args:
            db: Database session
            status: Filter by status
            priority: Filter by priority
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of BugReport instances
        """
        query = db.query(BugReport)

        if status:
            query = query.filter(BugReport.status == status)

        if priority:
            query = query.filter(BugReport.priority == priority)

        return query.order_by(BugReport.created_at.desc()).offset(offset).limit(limit).all()

    @staticmethod
    def get_bug_report_by_id(db: Session, report_id: str) -> Optional[BugReport]:
        """
        Get a bug report by its ID.

        Args:
            db: Database session
            report_id: UUID of the bug report

        Returns:
            BugReport instance or None if not found
        """
        try:
            return db.query(BugReport).filter(
                BugReport.id == uuid.UUID(report_id)
            ).first()
        except ValueError:
            return None

    @staticmethod
    def update_bug_report(
        db: Session,
        report_id: str,
        data: BugReportUpdate
    ) -> Optional[BugReport]:
        """
        Update a bug report.

        Args:
            db: Database session
            report_id: UUID of the bug report
            data: Update data

        Returns:
            Updated BugReport instance or None if not found
        """
        try:
            bug_report = db.query(BugReport).filter(
                BugReport.id == uuid.UUID(report_id)
            ).first()

            if not bug_report:
                return None

            if data.status is not None:
                bug_report.status = data.status

            if data.priority is not None:
                bug_report.priority = data.priority

            if data.admin_notes is not None:
                bug_report.admin_notes = data.admin_notes

            db.commit()
            db.refresh(bug_report)

            return bug_report
        except ValueError:
            return None
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to update bug report: {str(e)}")

    @staticmethod
    def delete_bug_report(db: Session, report_id: str) -> bool:
        """
        Delete a bug report by its ID.

        Args:
            db: Database session
            report_id: UUID of the bug report

        Returns:
            True if deleted, False if not found
        """
        try:
            bug_report = db.query(BugReport).filter(
                BugReport.id == uuid.UUID(report_id)
            ).first()

            if not bug_report:
                return False

            db.delete(bug_report)
            db.commit()
            return True
        except ValueError:
            return False
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to delete bug report: {str(e)}")
