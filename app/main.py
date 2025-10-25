from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.get import router as get_router
from app.api.routes.post import router as post_router
from app.api.routes.put import router as put_router

app = FastAPI(
    title="Evergreen API",
    version="1.0.0",
    description="A modular FastAPI backend template"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: gotta change this afterwards
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

# routers
app.include_router(get_router)
app.include_router(post_router)
app.include_router(put_router)