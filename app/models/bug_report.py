from sqlalchemy import Column, String, Text, DateTime, Enum
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
from app.functions.database import Base
import uuid
import enum


class BugReportStatus(str, enum.Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class BugReportPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class BugReport(Base):
    """Database model for storing user-submitted bug reports."""
    __tablename__ = "bug_reports"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Reporter information
    reporter_uid = Column(String(255), nullable=False)  # Firebase UID
    reporter_name = Column(String(255), nullable=False)
    reporter_email = Column(String(255), nullable=False)

    # Bug report content
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    steps_to_reproduce = Column(Text, nullable=True)

    # Classification
    priority = Column(
        Enum(
            BugReportPriority,
            values_callable=lambda x: [e.value for e in x],
            name='bug_report_priority'
        ),
        default=BugReportPriority.MEDIUM,
        nullable=False
    )
    status = Column(
        Enum(
            BugReportStatus,
            values_callable=lambda x: [e.value for e in x],
            name='bug_report_status'
        ),
        default=BugReportStatus.NEW,
        nullable=False
    )

    # Optional metadata
    browser_info = Column(String(500), nullable=True)
    page_url = Column(String(500), nullable=True)

    # Admin notes
    admin_notes = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<BugReport(id={self.id}, title={self.title}, status={self.status})>"
