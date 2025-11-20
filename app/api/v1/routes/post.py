

from fastapi import APIRouter, Depends
from pydantic import BaseModel

router = APIRouter(prefix="/user-data", tags=["Post"])



class UserData(BaseModel):
    name: str
    age: int
    email: str


@router.post("/")
def create_user_data(data: UserData):
    # Simulate saving user data
    return {"message": "User data created", "data": data}
