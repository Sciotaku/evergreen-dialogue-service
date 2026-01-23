#!/usr/bin/env python3
"""
Migration: Create dialogue_edit_logs table
Date: 2026-01-15

This migration creates a new table to track edit history for dialogues.
The table is self-contained and can be easily dropped if the feature needs to be removed.
"""

from sqlalchemy import create_engine, text
from app.core.settings import settings


def get_engine():
    """Get database engine with consistent configuration"""
    return create_engine(settings.database_url)


def run_migration():
    """Create dialogue_edit_logs table"""
    engine = get_engine()
    
    with engine.connect() as conn:
        # Start transaction
        trans = conn.begin()
        
        try:
            print("Creating dialogue_edit_logs table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS dialogue_edit_logs (
                    log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    dialogue_id UUID NOT NULL,
                    user_uid VARCHAR(128) NOT NULL,
                    user_email VARCHAR(255),
                    action VARCHAR(50) NOT NULL,
                    changes_summary TEXT,
                    old_dialogue_json JSONB,
                    new_dialogue_json JSONB,
                    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
                    CONSTRAINT fk_dialogue_edit_logs_dialogue
                        FOREIGN KEY (dialogue_id)
                        REFERENCES dialogues(dialogue_id)
                        ON DELETE CASCADE
                )
            """))
            
            # Create index on dialogue_id for faster lookups
            print("Creating index on dialogue_id...")
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_dialogue_edit_logs_dialogue_id 
                ON dialogue_edit_logs(dialogue_id)
            """))
            
            # Create index on created_at for sorting
            print("Creating index on created_at...")
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_dialogue_edit_logs_created_at 
                ON dialogue_edit_logs(created_at DESC)
            """))
            
            trans.commit()
            print("✓ Migration completed successfully!")
            
        except Exception as e:
            trans.rollback()
            print(f"✗ Migration failed: {str(e)}")
            raise


def rollback_migration():
    """
    Rollback function to remove the dialogue_edit_logs table.
    Run this to completely remove the edit log feature.
    """
    engine = get_engine()
    
    with engine.connect() as conn:
        trans = conn.begin()
        
        try:
            print("Dropping dialogue_edit_logs table...")
            conn.execute(text("DROP TABLE IF EXISTS dialogue_edit_logs CASCADE"))
            
            trans.commit()
            print("✓ Rollback completed successfully!")
            
        except Exception as e:
            trans.rollback()
            print(f"✗ Rollback failed: {str(e)}")
            raise


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "rollback":
        print("Running rollback...")
        rollback_migration()
    else:
        print("Running migration...")
        run_migration()
