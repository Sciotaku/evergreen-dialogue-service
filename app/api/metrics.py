from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.functions.database import get_db
from app.middleware.firebase_auth import get_current_user
from app.models.dialogue_event import DialogueEvent

router = APIRouter(prefix="/metrics", tags=["metrics"])


class MetricsEventIn(BaseModel):
    event_type: str = Field(..., pattern="^(chip_click|page_view|dialogue_open)$")
    dialogue_id: str
    page_id: str | None = None
    chip_id: str | None = None


@router.post("/event")
def log_event(
    payload: MetricsEventIn,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    user_id = user.get("uid") or user.get("email")
    if not user_id:
        raise HTTPException(status_code=401, detail="Missing user identity")

    ev = DialogueEvent(
        user_id=str(user_id),
        event_type=payload.event_type,
        dialogue_id=payload.dialogue_id,
        page_id=payload.page_id,
        chip_id=payload.chip_id,
    )
    db.add(ev)
    db.commit()

    return {"ok": True}
