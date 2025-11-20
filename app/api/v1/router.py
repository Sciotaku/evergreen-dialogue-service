from fastapi import APIRouter
from app.api.v1.routes.get import router as get_router
from app.api.v1.routes.post import router as post_router
from app.api.v1.routes.put import router as put_router
from app.api.v1.routes.notifications import router as notifications_router

router = APIRouter()

router.include_router(get_router)
router.include_router(post_router)
router.include_router(put_router)
router.include_router(notifications_router)


@router.get("/", tags=["Base"])
async def welcome():
    return {"message": "Welcome to the API! from v1 router"}