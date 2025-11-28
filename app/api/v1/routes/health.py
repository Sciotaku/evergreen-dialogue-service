from fastapi import APIRouter

router = APIRouter(prefix="/health", tags=["Health"])

# Basic health check endpoint
@router.get("")
def health_check():
    return {"status": "OK"}

# TODO: Thorough health checks (database connectivity, external service status, etc.)