from fastapi import APIRouter, HTTPException, Security, Depends
from app.api.v1.routes.post import router as post_router
from fastapi.security import api_key
import os

api_key_header = api_key.APIKeyHeader(name="X-API-KEY")

async def validate_api_key(key: str = Security(api_key_header)):
    if key != os.getenv("API_KEY"):
        raise HTTPException(
            status_code=401, detail="Unauthorized"
        )
    return None


router = APIRouter(prefix="/api", dependencies=[Depends(validate_api_key)])

@router.get("/")
async def welcome():
    return {"message": "Welcome to the API. Currently at v1 router endpoint."}

router.include_router(post_router)