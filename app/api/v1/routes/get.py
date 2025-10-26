from fastapi import APIRouter, Depends

router = APIRouter(prefix="/get", tags=["Get"])


@router.get("/health")
def health_check():
    return {"status": "OK"}