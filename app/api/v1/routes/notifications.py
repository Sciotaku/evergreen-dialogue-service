from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import logging
import time

from ....functions.notification import send_fcm_v1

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


@router.post("/send-fcm", response_model=FCMResponse)
async def send_fcm_notification(request: FCMRequest):
    """
    Send a Firebase Cloud Messaging notification to a specific device.
    
    - **device_token**: The FCM device token to send the notification to
    - **title**: The notification title
    - **body**: The notification body text
    - **data**: Optional additional data to include with the notification
    """
    try:
        # Send the FCM notification
        fcm_response = send_fcm_v1(
            token=request.device_token,
            title=request.title,
            body=request.body,
            data=request.data
        )
        
        # Check if the FCM response indicates success
        if "error" in fcm_response:
            logger.error(f"FCM error: {fcm_response['error']}")
            raise HTTPException(
                status_code=400,
                detail=f"FCM error: {fcm_response['error'].get('message', 'Unknown error')}"
            )
        
        logger.info(f"Successfully sent FCM notification to device: {request.device_token[:20]}...")
        
        return FCMResponse(
            success=True,
            message="Notification sent successfully",
            fcm_response=fcm_response
        )
        
    except ValueError as ve:
        # This catches service account file not found errors
        logger.error(f"Configuration error: {ve}")
        raise HTTPException(
            status_code=500,
            detail=f"Server configuration error: {str(ve)}"
        )
        
    except Exception as e:
        logger.error(f"Failed to send FCM notification: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send notification: {str(e)}"
        )


@router.post("/send-test-fcm")
async def send_test_notification(device_token: str):
    """
    Send a test FCM notification with predefined content.
    Useful for quick testing.
    
    - **device_token**: The FCM device token to send the test notification to
    """
    try:
        fcm_response = send_fcm_v1(
            token=device_token,
            title="Test Notification",
            body="This is a test notification from the Evergreen backend!",
            data={"test": "true", "timestamp": str(int(time.time()))}
        )
        
        if "error" in fcm_response:
            logger.error(f"FCM test error: {fcm_response['error']}")
            raise HTTPException(
                status_code=400,
                detail=f"FCM error: {fcm_response['error'].get('message', 'Unknown error')}"
            )
        
        return {
            "success": True,
            "message": "Test notification sent successfully",
            "fcm_response": fcm_response
        }
        
    except Exception as e:
        logger.error(f"Failed to send test FCM notification: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send test notification: {str(e)}"
        )


@router.post("/send-chat-notification")
async def send_chat_notification(device_token: str, dialogue_id: str = "sample-dialogue"):
    """
    Send a chat-specific FCM notification that will open a dialogue.
    
    - **device_token**: The FCM device token to send the notification to  
    - **dialogue_id**: The dialogue ID to open (defaults to 'sample-dialogue')
    """
    try:
        fcm_response = send_fcm_v1(
            token=device_token,
            title="New Chat Available!",
            body=f"A new dialogue is ready for you. Tap to start chatting!",
            data={
                "action": "open_chat",
                "dialogue_id": dialogue_id,
                "type": "chat_notification",
                "timestamp": str(int(time.time()))
            }
        )
        
        if "error" in fcm_response:
            logger.error(f"FCM chat notification error: {fcm_response['error']}")
            raise HTTPException(
                status_code=400,
                detail=f"FCM error: {fcm_response['error'].get('message', 'Unknown error')}"
            )
        
        logger.info(f"Successfully sent chat notification for dialogue: {dialogue_id}")
        
        return {
            "success": True,
            "message": f"Chat notification sent successfully for dialogue: {dialogue_id}",
            "fcm_response": fcm_response,
            "dialogue_id": dialogue_id
        }
        
    except Exception as e:
        logger.error(f"Failed to send chat FCM notification: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send chat notification: {str(e)}"
        )
