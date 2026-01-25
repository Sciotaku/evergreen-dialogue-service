
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.functions.database import Base, get_db
from app.middleware.auth import get_current_user
from app.models.dialogue import Dialogue
from app.models.analytics import DialogueEvent
import uuid
from datetime import date

# 1. Setup In-Memory DB
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

# 2. Override Auth
def override_get_current_user():
    return {
        'firebase_uid': 'test_user_123',
        'email': 'test@example.com',
        'name': 'Test User',
        'picture': None
    }

# 3. Apply Overrides
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = override_get_current_user

client = TestClient(app)

# 4. Create Tables
Base.metadata.create_all(bind=engine)

def setup_module(module):
    """
    Create a test dialogue with 4 pages
    """
    db = TestingSessionLocal()
    
    # Create test dialogue
    dialogue_id = uuid.uuid4()
    dialogue = Dialogue(
        dialogue_id=dialogue_id,
        name="Test Analytics Dialogue",
        dialogue_json={
            "pages": {
                "page1": {"bot_message": "1"},
                "page2": {"bot_message": "2"},
                "page3": {"bot_message": "3"},
                "page4": {"bot_message": "4"}
            }
        }
    )
    db.add(dialogue)
    db.commit()
    
    # Store ID for tests
    module.test_dialogue_id = str(dialogue_id)
    db.close()

def test_analytics_flow():
    dialogue_id = test_dialogue_id
    
    # 1. Check initial stats (should be 0)
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/stats")
    assert response.status_code == 200, response.text
    stats = response.json()
    assert stats['total_views'] == 0
    assert stats['unique_completers'] == 0
    
    # 2. Check initial user progress (should be 0)
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/user-progress")
    assert response.status_code == 200, response.text
    progress = response.json()
    assert progress['percentage'] == 0.0
    
    # 3. Track one view
    response = client.post("/api/v1/analytics/events", json={
        "dialogue_id": dialogue_id,
        "event_type": "view_page",
        "page_id": "page1"
    })
    assert response.status_code == 200
    
    # 4. Check stats incremented
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/stats")
    stats = response.json()
    assert stats['total_views'] == 1
    
    # 5. Check progress (1/4 = 0.25)
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/user-progress")
    progress = response.json()
    assert progress['percentage'] == 0.25
    
    # 6. View another page (page2)
    client.post("/api/v1/analytics/events", json={
        "dialogue_id": dialogue_id,
        "event_type": "view_page",
        "page_id": "page2"
    })
    
    # 7. Check progress (2/4 = 0.50)
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/user-progress")
    assert response.json()['percentage'] == 0.50
    
    # 8. View page3 (total 3/4 = 0.75) -> Should trigger distinct completer
    client.post("/api/v1/analytics/events", json={
        "dialogue_id": dialogue_id,
        "event_type": "view_page",
        "page_id": "page3"
    })
    
    # 9. Verify stats
    response = client.get(f"/api/v1/analytics/dialogues/{dialogue_id}/stats")
    stats = response.json()
    assert stats['total_views'] == 3
    assert stats['unique_completers'] == 1  # User has seen 75% which is >= 70%

    print("\n✅ Analytics verification passed!")
