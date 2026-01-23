# app/classes/dialogues.py
# Dialogue-related data classes

from pydantic import BaseModel
from datetime import datetime


# === Dialogue/Chat Models === #
class DialogueChip(BaseModel):
    """A single chip option in a dialogue"""
    label: str
    next_page: str


class DialoguePage(BaseModel):
    """A single page in a dialogue conversation"""
    bot_message: str
    input_type: str  # 'chips' or 'free'
    next_page: str | None = None  # For free input pages - single next destination
    chips: list[DialogueChip] = []
    media_url: str | None = None  # URL to media file (image, video, audio)
    media_type: str | None = None  # 'image', 'video', 'audio', or 'other'


class DialogueStructure(BaseModel):
    """Complete dialogue structure"""
    pages: dict[str, DialoguePage]


# === Dialogue Storage Models === #
class DialogueCreate(BaseModel):
    """
    Model for creating a new dialogue in the database.
    
    This model supports two creation modes:
    1. CSV-based: Provide dialogue_sheet with CSV data for parsing
    2. Empty dialogue: Omit dialogue_sheet to create an empty structure
    
    The dialogue_id is optional and will be auto-generated if not provided.
    """
    dialogue_id: str | None = None  # UUID as string - auto-generated if not provided
    name: str = "Untitled Dialogue"
    topic: str | None = None
    author_name: str | None = None
    dialogue_sheet: str | None = None  # Raw CSV data as string - optional for empty dialogues
    dialogue_json: str | None = None  # Parsed dialogue stringified in JSON format (important: fastapi has problems with dict fields in request bodies)
    
    # Intervention metadata for AI serving
    intervention_categories: list[str] | None = None
    relevance_description: str | None = None
    
    # Review workflow
    is_finalized: str | None = None
    reviewed_status: str | None = None
    date_of_most_recent_review: str | None = None
    review_comments: str | None = None
    project_assistant_making_edits: str | None = None
    due_date_for_edits: str | None = None
    changes_made: str | None = None
    second_review: str | None = None
    production_status: str | None = None  # "No", "In Production", "Needs to be put into production", "Changes needed by CC"
    notes: str | None = None


class DialogueResponse(BaseModel):
    """Model for dialogue response from database"""
    dialogue_id: str
    name: str
    topic: str | None = None
    author_name: str | None = None
    dialogue_sheet: str | None = None  # Raw CSV data as string
    dialogue_json: dict | None = None  # Parsed dialogue in JSON format
    
    # Intervention metadata for AI serving
    intervention_categories: list[str] | None = None
    relevance_description: str | None = None
    
    # Review workflow
    is_finalized: str | None = None
    reviewed_status: str | None = None
    date_of_most_recent_review: str | None = None
    review_comments: str | None = None
    project_assistant_making_edits: str | None = None
    due_date_for_edits: str | None = None
    changes_made: str | None = None
    second_review: str | None = None
    production_status: str | None = None
    notes: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    
    # Review statistics
    review_count: int = 0
    average_rating: float | None = None
    
    class Config:
        from_attributes = True


# === Parse-Only Models (no database storage) === #
class DialogueParseRequest(BaseModel):
    """Model for parsing CSV without storing in database"""
    csv_content: str  # Raw CSV data as a string


class DialogueParseResponse(BaseModel):
    """Model for parsed dialogue response (no storage)"""
    success: bool
    dialogue_json: dict | None = None
    error: str | None = None


class DialogueListResponse(BaseModel):
    """Model for paginated dialogue list response"""
    dialogues: list[DialogueResponse]
    total: int
    limit: int
    offset: int
