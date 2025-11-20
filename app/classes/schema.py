from pydantic import BaseModel
from datetime import datetime
from typing import Union

class DataPointBase(BaseModel):
    user: str
    timestamp: datetime
    varName: str
    varValue: Union[str, float, int, bool] 

class DataPointCreate(DataPointBase):
    pass 

class DataPointResponse(DataPointBase):
    id: int

    class Config:
        orm_mode = True