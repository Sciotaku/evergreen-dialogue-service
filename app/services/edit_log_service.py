"""
Edit Log Service

This module provides functions to log and retrieve dialogue edit history.
It's designed to be modular and can be easily removed if needed.

To remove this feature:
1. Stop calling log_dialogue_edit() in dialogue update endpoints
2. Remove this file
3. Run migration rollback: python migrations/20260115_create_dialogue_edit_logs.py rollback
4. Delete app/models/dialogue_edit_log.py
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import json
import copy

from app.models.dialogue_edit_log import DialogueEditLog


class EditLogService:
    """Service for managing dialogue edit logs"""
    
    @staticmethod
    def log_dialogue_edit(
        db: Session,
        dialogue_id: str,
        user_uid: str,
        user_email: Optional[str],
        action: str,
        old_dialogue_json: Optional[dict],
        new_dialogue_json: Optional[dict],
        changes_summary: Optional[str] = None
    ) -> DialogueEditLog:
        """
        Log a dialogue edit to the database.
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue being edited
            user_uid: Firebase UID of the user making the edit
            user_email: Email of the user (for display purposes)
            action: Type of action ('update', 'create', etc.)
            old_dialogue_json: Previous dialogue_json content (None for creates)
            new_dialogue_json: New dialogue_json content
            changes_summary: Optional brief description of changes
            
        Returns:
            Created DialogueEditLog instance
        """
        # Auto-generate changes summary if not provided
        if not changes_summary:
            changes_summary = EditLogService._generate_changes_summary(
                old_dialogue_json, 
                new_dialogue_json
            )
        
        log_entry = DialogueEditLog(
            dialogue_id=dialogue_id,
            user_uid=user_uid,
            user_email=user_email,
            action=action,
            changes_summary=changes_summary,
            old_dialogue_json=old_dialogue_json,
            new_dialogue_json=new_dialogue_json,
            created_at=datetime.now(timezone.utc)
        )
        
        db.add(log_entry)
        # NOTE: Do not commit here - use flush() to assign IDs
        # Caller commits in a separate transaction after main dialogue update succeeds
        db.flush()
        
        return log_entry
    
    @staticmethod
    def get_dialogue_edit_history(
        db: Session,
        dialogue_id: str,
        limit: Optional[int] = 50
    ) -> List[DialogueEditLog]:
        """
        Retrieve edit history for a specific dialogue.
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue
            limit: Maximum number of logs to return (default 50)
            
        Returns:
            List of DialogueEditLog entries, newest first
        """
        query = db.query(DialogueEditLog).filter(
            DialogueEditLog.dialogue_id == dialogue_id
        ).order_by(
            DialogueEditLog.created_at.desc()
        )
        
        if limit:
            query = query.limit(limit)
        
        return query.all()
    
    @staticmethod
    def get_log_by_id(
        db: Session,
        log_id: str
    ) -> Optional[DialogueEditLog]:
        """
        Retrieve a specific edit log entry by its ID.
        Used for restoring dialogues to previous versions.
        
        Args:
            db: Database session
            log_id: UUID of the log entry
            
        Returns:
            DialogueEditLog entry or None if not found
        """
        return db.query(DialogueEditLog).filter(
            DialogueEditLog.log_id == log_id
        ).first()
    
    @staticmethod
    def _generate_changes_summary(
        old_json: Optional[dict],
        new_json: Optional[dict]
    ) -> str:
        """
        Generate a brief summary of what changed between two dialogue_json versions.
        
        Args:
            old_json: Previous dialogue_json
            new_json: New dialogue_json
            
        Returns:
            String describing the changes
        """
        if old_json is None:
            return "Dialogue created"
        
        if new_json is None:
            return "Dialogue deleted"
        
        # Compare page counts
        old_pages = old_json.get('pages', {}) if old_json else {}
        new_pages = new_json.get('pages', {}) if new_json else {}
        
        old_page_count = len(old_pages)
        new_page_count = len(new_pages)
        
        changes = []
        
        if new_page_count > old_page_count:
            changes.append(f"Added {new_page_count - old_page_count} page(s)")
        elif new_page_count < old_page_count:
            changes.append(f"Removed {old_page_count - new_page_count} page(s)")
        
        # Check for modified pages
        modified_pages = []
        for page_id in set(old_pages.keys()) & set(new_pages.keys()):
            if old_pages[page_id] != new_pages[page_id]:
                modified_pages.append(page_id)
        
        if modified_pages:
            changes.append(f"Modified {len(modified_pages)} page(s)")
        
        if not changes:
            return "Dialogue structure unchanged"
        
        return ", ".join(changes)
    
    @staticmethod
    def delete_dialogue_logs(db: Session, dialogue_id: str) -> int:
        """
        Delete all edit logs for a specific dialogue.
        Useful when a dialogue is deleted.
        
        Args:
            db: Database session
            dialogue_id: UUID of the dialogue
            
        Returns:
            Number of logs deleted
            
        Note:
            Does not commit - caller manages the transaction.
            Uses flush() to execute the DELETE immediately while allowing
            caller to control the transaction boundary (commit/rollback).
        """
        count = db.query(DialogueEditLog).filter(
            DialogueEditLog.dialogue_id == dialogue_id
        ).delete()
        
        # Flush to execute DELETE statement immediately
        # Caller decides whether to commit or rollback
        db.flush()
        
        return count
