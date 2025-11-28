from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import logging
import time

from ....functions.notification import send_fcm

router = APIRouter(prefix="/notifications", tags=["Notifications"])

logger = logging.getLogger(__name__)


class FCMRequest(BaseModel):
    device_token: str = Field(..., description="Firebase device token")
    title: str = Field(..., description="Notification title")
    body: str = Field(..., description="Notification body")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Additional data payload")


class FCMResponse(BaseModel):
    success: bool
    message: str
    fcm_response: Optional[Dict[str, Any]] = None

@router.post("/send-dialogue-trigger")
async def send_dialogue_trigger(device_token: str, dialogue_id: str = "sample-dialogue"):
    try:
        fcm_response = send_fcm(
            token=device_token,
            title="Hey!",
            body=f"I noticed you might want to talk about DBA.",
            data={
                "action": "open_chat",
                "dialogue_id": dialogue_id,
                "timestamp": str(int(time.time()))
            }
        )
        
        if "error" in fcm_response:
            logger.error(f"FCM dialogue notification error: {fcm_response['error']}")
            raise HTTPException(
                status_code=400,
                detail=f"FCM error: {fcm_response['error'].get('message', 'Unknown error')}"
            )

        logger.info(f"Successfully sent dialogue notification for dialogue: {dialogue_id}")

        return {
            "success": True,
            "message": f"Dialogue notification sent successfully for dialogue: {dialogue_id}",
            "fcm_response": fcm_response,
            "dialogue_id": dialogue_id
        }
        
    except Exception as e:
        logger.error(f"Failed to send chat FCM notification: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send chat notification: {str(e)}"
        )
