from pydantic import BaseModel
from datetime import datetime

class DataPointBase(BaseModel):
    user: str
    timestamp: datetime
    varName: str
    varValue: float

class DataPointCreate(DataPointBase):
    pass 

class DataPointResponse(DataPointBase):
    id: int

    class Config:
        orm_mode = True