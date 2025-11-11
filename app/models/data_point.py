from app.functions.database import Base
from sqlalchemy import Column, Integer, Float, String, TIMESTAMP, Boolean, text

class BaseDataPoint(Base):
    __abstract__ = True

    id = Column(Integer, primary_key=True, nullable=False)
    user = Column(String, nullable=False)
    timestamp = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
    varName = Column(String, nullable=False)
    varValue = Column(String, nullable=False)  