"""
Create reviewers table migration
Run: python3 migrations/create_reviewers_table.py
"""

from sqlalchemy import create_engine, text
from app.core.settings import settings
from app.models.reviewer import Reviewer
from app.functions.database import Base
from app.services.reviewer_service import ReviewerService
from app.functions.database import sessionLocal

def create_reviewers_table():
    """Create the reviewers table and initialize default reviewers"""
    database_url = settings.database_url
    print("Connecting to database...")
    
    engine = create_engine(database_url)
    
    try:
        print("\nCreating reviewers table...")
        Base.metadata.create_all(bind=engine, tables=[Reviewer.__table__])
        print("✅ Reviewers table created successfully!")
        
        # Verify table
        with engine.connect() as connection:
            result = connection.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_name = 'reviewers'"
            ))
            
            if result.fetchone():
                print("✅ Verified: reviewers table exists")
                
                # Show structure
                result = connection.execute(text(
                    """
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_name = 'reviewers'
                    ORDER BY ordinal_position
                    """
                ))
                
                print("\nTable Structure:")
                print("Column Name          | Data Type            | Nullable")
                print("-" * 65)
                for row in result:
                    print(f"{row[0]:20} | {row[1]:20} | {row[2]}")
        
        # Initialize default reviewers
        print("\nInitializing default reviewers...")
        db = sessionLocal()
        try:
            ReviewerService.initialize_default_reviewers(db)
        finally:
            db.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise
    finally:
        engine.dispose()

if __name__ == "__main__":
    print("=" * 65)
    print("Creating Reviewers Table")
    print("=" * 65)
    create_reviewers_table()
    print("\n" + "=" * 65)
    print("Migration completed!")
    print("=" * 65)
