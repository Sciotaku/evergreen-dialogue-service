from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.router import router as api_router

app = FastAPI(
    title="Evergreen Python API",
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
app.include_router(api_router, prefix="/api")


# Basic root endpoint
@app.get("/")
async def root():
    return {"message": "Welcome to the API. Currently at root endpoint."}