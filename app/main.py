from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.api.router import router as api_router
from app.functions.handlers import logger_exception_handler
from app.middleware.firebase_auth import initialize_firebase
from dotenv import load_dotenv

from fastapi import FastAPI
from app.functions.database import engine
from app.models import sensor_models

load_dotenv()

# Initialize Firebase Admin SDK
print("Initializing Firebase Admin SDK...")
initialize_firebase()
print("Firebase Admin SDK initialized successfully!")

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

app.exception_handler(HTTPException)(logger_exception_handler)

# create tables
sensor_models.BaseDataPoint.metadata.create_all(bind=engine)

# Basic root endpoint
@app.get("/")
async def root():
    return {"message": "Welcome to the API. Currently at root endpoint."}