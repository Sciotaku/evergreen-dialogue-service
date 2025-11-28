# app/core/settings.py
from pydantic_settings import BaseSettings
from typing import Optional

from app.services.token_store import InMemoryTokenStore
from app.services.user_context_service import UserContextService

class Settings(BaseSettings):
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    postgres_host: Optional[str] = None
    postgres_port: Optional[int] = None
    postgres_db: Optional[str] = None

    database_url: str

    class Config:
        env_file = ".env"

settings = Settings()

# Application-level service singletons
TOKEN_STORE = InMemoryTokenStore()
USER_CONTEXT_SERVICE = UserContextService(TOKEN_STORE)
