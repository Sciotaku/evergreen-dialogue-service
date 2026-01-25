from sqlalchemy import Column, BigInteger, String, DateTime, text
from app.functions.database import Base

class DialogueEvent(Base):
    __tablename__ = "dialogue_events"
    __table_args__ = {"extend_existing": True}

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=False)
    event_type = Column(String(32), nullable=False)
    dialogue_id = Column(String(128), nullable=False)
    page_id = Column(String(128), nullable=True)
    chip_id = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
