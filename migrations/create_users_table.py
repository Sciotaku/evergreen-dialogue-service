"""
Create users table migration
Run: python3 create_users_table.py
"""

import asyncio
from sqlalchemy import create_engine, text
from app.core.settings import settings
from app.models.user import User
from app.functions.database import Base

def create_users_table():
    """Create the users table"""
    database_url = settings.database_url
    print(f"Connecting to database...")
    
    engine = create_engine(database_url)
    
    try:
        print("\nCreating users table...")
        Base.metadata.create_all(bind=engine, tables=[User.__table__])
        print("✅ Users table created successfully!")
        
        # Verify table
        with engine.connect() as connection:
            result = connection.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_name = 'users'"
            ))
            
            if result.fetchone():
                print("✅ Verified: users table exists")
                
                # Show structure
                result = connection.execute(text(
                    """
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_name = 'users'
                    ORDER BY ordinal_position
                    """
                ))
                
                print("\nTable Structure:")
                print("Column Name          | Data Type            | Nullable")
                print("-" * 65)
                for row in result:
                    print(f"{row[0]:20} | {row[1]:20} | {row[2]}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise
    finally:
        engine.dispose()

if __name__ == "__main__":
    print("=" * 65)
    print("Creating Users Table")
    print("=" * 65)
    create_users_table()
    print("\n" + "=" * 65)
    print("Migration completed!")
    print("=" * 65)
