from fastapi import APIRouter
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.dialogues import router as dialogues_router
from app.api.v1.routes.users import router as users_router
from app.api.v1.routes.reviewers import router as reviewers_router
from app.api.v1.routes.media_library import router as media_library_router
from app.api.v1.routes.bug_reports import router as bug_reports_router
from app.api.analytics import router as analytics_router

router = APIRouter()

router.include_router(health_router)
router.include_router(dialogues_router)
router.include_router(users_router)
router.include_router(reviewers_router)
router.include_router(media_library_router)
router.include_router(bug_reports_router)
router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])


@router.get("/", tags=["Base"])
async def welcome():
    return {"message": "Welcome to the API! from v1 router"}
