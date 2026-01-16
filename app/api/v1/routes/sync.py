"""
Sync API Routes

Provides endpoints for synchronizing data from external sources (Google Sheets) to the database.
Admin-only operations that fetch, match, and update records with smart duplicate handling.

Key features:
- Fetches dialogues from Google Sheets tracker via fetch_csvs
- Matches by dialogue_id or normalized name
- Updates changed records, skips unchanged, creates new
- Returns detailed results with counts and error tracking
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, List
from collections import defaultdict
import asyncio

from app.functions.database import get_db
from app.services.dialogue_service import DialogueService
from app.middleware.firebase_auth import get_current_user
from app.services.user_service import UserService

# Import the fetch_csvs function from test directory
import sys
import os
from pathlib import Path

# Add test directory to path to import fetch_csvs
backend_root = Path(__file__).resolve().parent.parent.parent.parent.parent
test_dir = backend_root / "test"
if str(test_dir) not in sys.path:
    sys.path.insert(0, str(test_dir))

try:
    from app.services.fetch_csvs import fetch_csvs
except ImportError as e:
    raise ImportError(f"Could not import fetch_csvs from {test_dir}. Error: {e}")

router = APIRouter(prefix="/sync", tags=["Sync"])


def require_admin(current_user_data: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dependency to require admin role"""
    user = UserService.get_user_by_uid(db, current_user_data['firebase_uid'])
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.role != 'admin':
        raise HTTPException(
            status_code=403,
            detail="Admin access required for sync operations"
        )
    
    return user


def normalize_name(name: str) -> str:
    """Normalize dialogue name for comparison"""
    if not name:
        return ""
    return " ".join(str(name).strip().lower().split())


def sheets_equal(a, b):
    """Check if two dialogue sheets are equal (normalized)"""
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return a.strip() == b.strip()


def choose_canonical_record(records: List) -> Dict:
    """
    Choose canonical record from duplicates:
    1) Prefer numeric-style ID (legacy format with 12-digit suffix)
    2) Prefer earliest date_added
    3) Fallback to first record
    """
    # Check for numeric-style IDs
    numeric = []
    for r in records:
        did = r.get("dialogue_id") or ""
        if len(str(did)) == 36 and str(did).split("-")[-1].isdigit() and len(str(did).split("-")[-1]) == 12:
            numeric.append(r)
    
    if numeric:
        numeric.sort(key=lambda r: (r.get("date_added") or ""))
        return numeric[0]
    
    # Sort by date_added
    with_dates = [(r.get("date_added") or "", r) for r in records]
    with_dates.sort(key=lambda x: x[0])
    
    if with_dates and with_dates[0][0]:
        return with_dates[0][1]
    
    return records[0]


@router.post("/dialogues", dependencies=[Depends(require_admin)])
async def sync_dialogues_from_tracker(db: Session = Depends(get_db)):
    """
    Sync dialogues from Google Sheets tracker to database.
    
    This endpoint:
    1. Fetches all dialogues from the tracker
    2. Matches them to existing DB records by ID or normalized name
    3. Updates records if content changed, skips if unchanged, creates new ones
    
    Requires admin authentication.
    
    Returns:
        Summary with counts of created, updated, skipped, and failed dialogues
    """
    try:
        # Fetch existing dialogues from database (get_all_dialogues returns List[Dialogue])
        existing_list = DialogueService.get_all_dialogues(db, limit=None, offset=0)
        
        # Build lookup maps
        id_map = {}
        name_map = defaultdict(list)
        
        for dlg in existing_list:
            # Convert Dialogue model to dict
            did = str(dlg.dialogue_id)
            name = dlg.name or ""
            nname = normalize_name(name)
            
            dlg_dict = {
                "dialogue_id": did,
                "name": dlg.name,
                "dialogue_sheet": dlg.dialogue_sheet,
                "created_at": dlg.created_at.isoformat() if dlg.created_at else None,
            }
            
            if did:
                id_map[did] = dlg_dict
            if nname:
                name_map[nname].append(dlg_dict)
        
        # Fetch dialogues from tracker with reduced parallelism for server stability
        # Use asyncio.to_thread to prevent blocking the event loop
        loop = asyncio.get_event_loop()
        tracker_dialogues = await loop.run_in_executor(
            None,  # Use default executor
            fetch_csvs,  # Function to run
            False,  # filter_production_only
            None,  # service_account_key
            3  # max_workers (reduced for stability)
        )
        
        # Process each dialogue
        results = {
            "created": [],
            "updated": [],
            "skipped": [],
            "failed": []
        }
        
        for dialogue in tracker_dialogues:
            try:
                did = dialogue.get("dialogue_id")
                name_raw = dialogue.get("name") or ""
                nname = normalize_name(name_raw)
                sheet = dialogue.get("dialogue_sheet")
                
                target = None
                target_id = None
                match_reason = None
                
                # Try to match by ID first
                if did and did in id_map:
                    target = id_map[did]
                    target_id = did
                    match_reason = "id"
                # Then try normalized name
                elif nname and nname in name_map:
                    candidates = name_map[nname]
                    canonical = choose_canonical_record(candidates)
                    target = canonical
                    target_id = canonical.get("dialogue_id")
                    match_reason = "name"
                
                # If found, check if update needed
                if target:
                    existing_sheet = target.get("dialogue_sheet")
                    if sheets_equal(existing_sheet, sheet):
                        results["skipped"].append({
                            "name": name_raw,
                            "dialogue_id": target_id,
                            "reason": f"unchanged (matched by {match_reason})"
                        })
                        continue
                    
                    # Update existing record
                    try:
                        from app.classes.dialogues import DialogueCreate
                        update_data = DialogueCreate(**dialogue)
                        await DialogueService.update_dialogue(target_id, update_data, db)
                        results["updated"].append({
                            "name": name_raw,
                            "dialogue_id": target_id,
                            "reason": f"matched by {match_reason}"
                        })
                    except Exception as e:
                        results["failed"].append({
                            "name": name_raw,
                            "dialogue_id": target_id,
                            "error": str(e)
                        })
                else:
                    # Create new record
                    try:
                        from app.classes.dialogues import DialogueCreate
                        create_data = DialogueCreate(**dialogue)
                        created = await DialogueService.create_dialogue(create_data, db)
                        results["created"].append({
                            "name": name_raw,
                            "dialogue_id": str(created.dialogue_id)
                        })
                    except Exception as e:
                        results["failed"].append({
                            "name": name_raw,
                            "error": str(e)
                        })
                        
            except Exception as e:
                results["failed"].append({
                    "name": dialogue.get("name", "unknown"),
                    "error": str(e)
                })
        
        # Build summary
        summary = {
            "total_processed": len(tracker_dialogues),
            "created": len(results["created"]),
            "updated": len(results["updated"]),
            "skipped": len(results["skipped"]),
            "failed": len(results["failed"]),
            "details": results
        }
        
        return summary
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to sync dialogues: {str(e)}"
        )
