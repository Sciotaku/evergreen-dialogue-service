#!/usr/bin/env python3
"""
Quick script to promote a user to admin role.
Usage: python make_admin.py <email>
"""

import sys
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.user import User

# Load environment variables from project root
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(project_root, '.env'))

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("ERROR: DATABASE_URL not found in .env file")
    sys.exit(1)

def make_admin(email: str):
    """Promote a user to admin role by email"""
    
    # Create database connection
    engine = create_engine(DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        # Search for user by email
        user = db.query(User).filter(User.email == email.lower()).first()
        
        if not user:
            print(f"ERROR: No user found with email: {email}")
            print(f"\nThe user must sign in to the application at least once before being promoted to admin.")
            return False
        
        # Check if already admin
        if user.role == 'admin':
            print(f"User {email} is already an admin!")
            return True
        
        # Update role to admin
        old_role = user.role
        user.role = 'admin'
        db.commit()
        
        print(f"SUCCESS: User {email} promoted from '{old_role}' to 'admin'!")
        print(f"\nUser Details:")
        print(f"  - Name: {user.name}")
        print(f"  - Email: {user.email}")
        print(f"  - Firebase UID: {user.firebase_uid}")
        print(f"  - Role: {user.role}")
        
        return True
        
    except Exception as e:
        db.rollback()
        print(f"ERROR: Failed to update user: {e}")
        return False
        
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python make_admin.py <email>")
        print("Example: python make_admin.py you@dartmouth.edu")
        sys.exit(1)
    
    email = sys.argv[1]
    
    print(f"Attempting to promote {email} to admin role...\n")
    
    success = make_admin(email)
    
    if not success:
        sys.exit(1)
