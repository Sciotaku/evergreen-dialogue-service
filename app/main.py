from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.api.router import router as api_router
from app.api.metrics import router as metrics_router
from app.functions.handlers import logger_exception_handler
from app.middleware.firebase_auth import initialize_firebase


load_dotenv()

# Initialize Firebase Admin SDK
print("Initializing Firebase Admin SDK...")
initialize_firebase()
print("Firebase Admin SDK initialized successfully!")

app = FastAPI(
    title="Evergreen Python API",
    version="1.0.0",
    description="A modular FastAPI backend template",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# routers
app.include_router(api_router, prefix="/api")
app.include_router(metrics_router, prefix="/api/v1")

app.exception_handler(HTTPException)(logger_exception_handler)

# Basic root endpoint
@app.get("/")
async def root():
    return {"message": "Welcome to the API. Currently at root endpoint."}
