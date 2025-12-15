# app/classes/dialogues.py
# Dialogue-related data classes

from pydantic import BaseModel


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


class DialogueStructure(BaseModel):
    """Complete dialogue structure"""
    pages: dict[str, DialoguePage]


# === Dialogue Storage Models === #
class DialogueCreate(BaseModel):
    """Model for creating a new dialogue in the database"""
    dialogue_id: str  # UUID as string
    name: str
    week: str | None = None
    team: str | None = None
    topic: str | None = None
    author_name: str | None = None
    dialogue_sheet: str  # Raw CSV data as string
    dialogue_json: str | None = None  # Parsed dialogue stringified in JSON format (important: fastapi has problems with dict fields in request bodies)
    tab_name: str | None = None
    date_added: str | None = None  # ISO date string
    meets_basic_requirements: str | None = None
    reviewed_status: str | None = None
    basic_reviewer: str | None = None
    advanced_reviewer: str | None = None
    date_of_most_recent_review: str | None = None
    review_comments: str | None = None
    project_assistant_making_edits: str | None = None
    due_date_for_edits: str | None = None
    changes_made: str | None = None
    second_review: str | None = None
    production_status: str | None = None  # "No", "In Production", "Needs to be put into production", "Changes needed by CC"
    dialogflow_team_member: str | None = None
    notes_from_production_team: str | None = None
    notes: str | None = None


class DialogueResponse(BaseModel):
    """Model for dialogue response from database"""
    dialogue_id: str
    name: str
    week: str | None = None
    team: str | None = None
    topic: str | None = None
    author_name: str | None = None
    tab_name: str | None = None
    dialogue_sheet: str | None = None  # Raw CSV data as string
    dialogue_json: dict | None = None  # Parsed dialogue in JSON format
    date_added: str | None = None
    meets_basic_requirements: str | None = None
    reviewed_status: str | None = None
    basic_reviewer: str | None = None
    advanced_reviewer: str | None = None
    date_of_most_recent_review: str | None = None
    review_comments: str | None = None
    project_assistant_making_edits: str | None = None
    due_date_for_edits: str | None = None
    changes_made: str | None = None
    second_review: str | None = None
    production_status: str | None = None
    dialogflow_team_member: str | None = None
    notes_from_production_team: str | None = None
    notes: str | None = None
    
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
