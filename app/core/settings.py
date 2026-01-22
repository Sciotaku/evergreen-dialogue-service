# app/core/settings.py
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    postgres_host: Optional[str] = None
    postgres_port: Optional[int] = None
    postgres_db: Optional[str] = None

    database_url: str
    openai_api_key: Optional[str] = None
    ai_model_fallbacks: Optional[str] = None

    class Config:
        env_file = ".env"
        extra = "allow"  # Allow extra fields from .env

settings = Settings()

# Application-level singletons (keep settings here); token store and user-context
# services were removed as part of the cleanup to focus on dialogue management.
