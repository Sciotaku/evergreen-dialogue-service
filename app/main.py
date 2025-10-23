from fastapi import FastAPI
from app.api.routes.get import router as get_router
from app.api.routes.post import router as post_router
# from app.functions.exceptions import add_exception_handlers

app = FastAPI(
    title="Evergreen API",
    version="1.0.0",
    description="A modular FastAPI backend template"
)

# Include Routers
app.include_router(get_router)
app.include_router(post_router)

# Add global exception handlers
# add_exception_handlers(app)
