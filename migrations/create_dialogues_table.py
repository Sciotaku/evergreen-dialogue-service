"""
Database migration script to create the dialogues table.
Run this file to create the dialogues table in your database.
"""

from app.functions.database import engine, Base
from app.models.dialogue import Dialogue

def create_dialogues_table():
    """Create the dialogues table in the database"""
    print("Creating dialogues table...")
    
    try:
        # Create only the dialogues table
        Dialogue.__table__.create(engine, checkfirst=True)
        print("✅ Dialogues table created successfully!")
        
    except Exception as e:
        print(f"Error creating dialogues table: {str(e)}")
        raise

if __name__ == "__main__":
    create_dialogues_table()
