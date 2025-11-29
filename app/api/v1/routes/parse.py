import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ....functions.parse import parse_dialogue_data

router = APIRouter(prefix="/parse", tags=["Post"])


class DialoguePayload(BaseModel):
    """Payload for dialogue parsing endpoint"""
    dialogue: str


@router.post("/dialogue")
async def parse_dialogue(payload: DialoguePayload):
    """
    Endpoint to parse dialogue data from a stringified representation of a conversation spreadsheet.
    
    Args:
        payload: Object containing 'dialogue' string with CSV data
        
    Returns:
        Parsed and validated dialogue structure
        
    Raises:
        HTTPException: 400 for invalid input, 500 for processing errors
    """
    try:
        if not payload.dialogue or not payload.dialogue.strip():
            raise HTTPException(
                status_code=400,
                detail="Invalid input: 'dialogue' field must contain CSV data"
            )
        
        parsed_data = await parse_dialogue_data(payload.dialogue)
        
        return {
            "message": "Dialogue data parsed successfully",
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "parsedDialogue": parsed_data,
        }
        
    except ValueError as e:
        # Input validation errors
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        # Log the full error for debugging
        print(f"Error parsing dialogue data: {str(e)}")
        error_message = str(e)
        
        # Return detailed error to help debug
        raise HTTPException(
            status_code=500,
            detail=f"Error parsing dialogue: {error_message}"
        )
