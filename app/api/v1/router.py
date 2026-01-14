from fastapi import APIRouter
from app.api.v1.routes.device_data import router as device_data_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.notifications import router as notifications_router
from app.api.v1.routes.dialogues import router as dialogues_router
from app.api.v1.routes.users import router as users_router
from app.api.v1.routes.reviewers import router as reviewers_router
from app.api.v1.routes.sync import router as sync_router

router = APIRouter()

router.include_router(device_data_router)
router.include_router(health_router)
router.include_router(notifications_router)
router.include_router(dialogues_router)
router.include_router(users_router)
router.include_router(reviewers_router)
router.include_router(sync_router)


@router.get("/", tags=["Base"])
async def welcome():
    return {"message": "Welcome to the API! from v1 router"}