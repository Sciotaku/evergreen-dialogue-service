from sqlalchemy.orm import Session
from sqlalchemy import func, distinct, case
from app.models.analytics import DialogueEvent
from app.models.dialogue import Dialogue
import logging

logger = logging.getLogger(__name__)

class AnalyticsService:
    @staticmethod
    def track_event(db: Session, dialogue_id: str, user_id: str, event_type: str, page_id: str = None, metadata: str = None):
        """
        Record a new analytics event
        """
        event = DialogueEvent(
            dialogue_id=dialogue_id,
            user_id=user_id,
            event_type=event_type,
            page_id=page_id,
            metadata_json=metadata
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @staticmethod
    def get_dialogue_stats(db: Session, dialogue_id: str):
        """
        Get aggregate stats for a dialogue:
        - Total views (total navigational clicks)
        - Unique completers (users who viewed >= 70% of pages)
        """
        # 1. Total views (raw count of 'view_page' events)
        total_views = db.query(func.count(DialogueEvent.id)).filter(
            DialogueEvent.dialogue_id == dialogue_id,
            DialogueEvent.event_type == 'view_page'
        ).scalar()
        
        # 2. Get total pages in the dialogue
        dialogue = db.query(Dialogue).filter(Dialogue.dialogue_id == dialogue_id).first()
        if not dialogue or not dialogue.dialogue_json or 'pages' not in dialogue.dialogue_json:
            total_pages = 0
        else:
            total_pages = len(dialogue.dialogue_json.get('pages', {}))
            
        if total_pages == 0:
            return {"total_views": total_views, "unique_completers": 0}
            
        # 3. Calculate completion per user
        # user_id -> set(page_ids_viewed)
        events = db.query(DialogueEvent.user_id, DialogueEvent.page_id).filter(
            DialogueEvent.dialogue_id == dialogue_id,
            DialogueEvent.event_type == 'view_page',
            DialogueEvent.page_id.isnot(None)
        ).all()
        
        user_pages = {}
        for user_id, page_id in events:
            if user_id not in user_pages:
                user_pages[user_id] = set()
            user_pages[user_id].add(page_id)
            
        # Count users who have seen >= 70% of pages
        unique_completers = 0
        threshold = 0.7
        
        for user_id, pages_viewed in user_pages.items():
            coverage = len(pages_viewed) / total_pages
            if coverage >= threshold:
                unique_completers += 1
                
        return {
            "total_views": total_views,
            "unique_completers": unique_completers
        }

    @staticmethod
    def get_user_progress(db: Session, dialogue_id: str, user_id: str):
        """
        Get the completion percentage for a specific user
        """
        # Get total pages
        dialogue = db.query(Dialogue).filter(Dialogue.dialogue_id == dialogue_id).first()
        if not dialogue or not dialogue.dialogue_json or 'pages' not in dialogue.dialogue_json:
            return {"percentage": 0.0}
            
        total_pages = len(dialogue.dialogue_json.get('pages', {}))
        if total_pages == 0:
            return {"percentage": 100.0}
            
        # Get unique pages viewed by user
        viewed_count = db.query(func.count(distinct(DialogueEvent.page_id))).filter(
            DialogueEvent.dialogue_id == dialogue_id,
            DialogueEvent.user_id == user_id,
            DialogueEvent.event_type == 'view_page'
        ).scalar()
        
        percentage = min(1.0, viewed_count / total_pages)
        return {"percentage": percentage}
