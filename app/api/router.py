# app/api/router.py

from fastapi import APIRouter
from app.api.v1.router import router as v1_router
        
router = APIRouter()

router.include_router(v1_router, prefix="/v1")

@router.get("/")
async def welcome():
    return {"message": "Welcome to the API. Currently at main router endpoint."}


