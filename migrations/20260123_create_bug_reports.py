"""
Migration: Create bug_reports table
Date: 2026-01-23
Description: Creates a new table for storing user-submitted bug reports
"""

import os
import sys
from sqlalchemy import create_engine, text

# Add parent directory to path to import settings
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.settings import settings


def run_migration():
    """Create bug_reports table with status and priority enums"""
    engine = create_engine(settings.database_url)

    with engine.connect() as conn:
        # Create status enum type
        conn.execute(text("""
            DO $$ BEGIN
                CREATE TYPE bug_report_status AS ENUM ('new', 'in_progress', 'resolved', 'closed');
            EXCEPTION
                WHEN duplicate_object THEN null;
            END $$;
        """))

        # Create priority enum type
        conn.execute(text("""
            DO $$ BEGIN
                CREATE TYPE bug_report_priority AS ENUM ('low', 'medium', 'high', 'critical');
            EXCEPTION
                WHEN duplicate_object THEN null;
            END $$;
        """))

        # Create bug_reports table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS bug_reports (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                reporter_uid VARCHAR(255) NOT NULL,
                reporter_name VARCHAR(255) NOT NULL,
                reporter_email VARCHAR(255) NOT NULL,
                title VARCHAR(255) NOT NULL,
                description TEXT NOT NULL,
                steps_to_reproduce TEXT,
                priority bug_report_priority NOT NULL DEFAULT 'medium',
                status bug_report_status NOT NULL DEFAULT 'new',
                browser_info VARCHAR(500),
                page_url VARCHAR(500),
                admin_notes TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                updated_at TIMESTAMP WITH TIME ZONE
            );
        """))

        # Create index on status for filtering
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_bug_reports_status
            ON bug_reports(status);
        """))

        # Create index on priority for filtering
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_bug_reports_priority
            ON bug_reports(priority);
        """))

        # Create index on created_at for sorting
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_bug_reports_created_at
            ON bug_reports(created_at DESC);
        """))

        # Create index on reporter_uid for potential user queries
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_bug_reports_reporter_uid
            ON bug_reports(reporter_uid);
        """))

        conn.commit()
        print("✅ Successfully created bug_reports table with enums and indexes")


def rollback_migration():
    """Drop bug_reports table and enum types"""
    engine = create_engine(settings.database_url)

    with engine.connect() as conn:
        conn.execute(text("DROP TABLE IF EXISTS bug_reports CASCADE;"))
        conn.execute(text("DROP TYPE IF EXISTS bug_report_status;"))
        conn.execute(text("DROP TYPE IF EXISTS bug_report_priority;"))
        conn.commit()
        print("✅ Successfully dropped bug_reports table and enum types")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "rollback":
        rollback_migration()
    else:
        run_migration()
