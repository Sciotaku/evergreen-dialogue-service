#!/usr/bin/env python3
"""
Migration: Add created_at and updated_at timestamps to dialogues table
Date: 2026-01-13
"""

from sqlalchemy import create_engine, text
from app.core.settings import settings


def run_migration():
    """Add timestamp columns to dialogues table"""
    engine = create_engine(settings.database_url)
    
    with engine.connect() as conn:
        # Start transaction
        trans = conn.begin()
        
        try:
            # Add created_at column with default value
            print("Adding created_at column...")
            conn.execute(text("""
                ALTER TABLE dialogues 
                ADD COLUMN IF NOT EXISTS created_at timestamptz DEFAULT now()
            """))
            
            # Add updated_at column
            print("Adding updated_at column...")
            conn.execute(text("""
                ALTER TABLE dialogues 
                ADD COLUMN IF NOT EXISTS updated_at timestamptz
            """))
            
            # Set initial updated_at values for existing rows
            print("Setting initial updated_at values...")
            conn.execute(text("""
                UPDATE dialogues 
                SET updated_at = now() 
                WHERE updated_at IS NULL
            """))
            
            # Optional: Migrate date_added to created_at for legacy data
            # This preserves the original date_added as created_at
            print("Migrating date_added to created_at for legacy records...")
            conn.execute(text("""
                UPDATE dialogues 
                SET created_at = date_added::timestamptz 
                WHERE date_added IS NOT NULL 
                  AND created_at = now()::date::timestamptz
            """))
            
            # Commit transaction
            trans.commit()
            print("✓ Migration completed successfully!")
            
        except Exception as e:
            # Rollback on error
            trans.rollback()
            print(f"✗ Migration failed: {str(e)}")
            raise


if __name__ == "__main__":
    print("Running migration: Add dialogue timestamps")
    print("=" * 50)
    run_migration()
