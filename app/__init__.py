from fastapi import FastAPI, HTTPException

from app.api.v1 import router as api_router
from app.functions.handlers import logger_exception_handler

from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.exception_handler(HTTPException)(logger_exception_handler)

app.include_router(api_router)
