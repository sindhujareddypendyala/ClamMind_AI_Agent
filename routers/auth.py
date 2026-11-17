from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel, Field
from typing import Optional
import database.db_manager as db
from utils.auth import get_current_user_id

router = APIRouter()

class ProfileSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(20, ge=1, le=120)
    occupation: str = Field("", max_length=100)

@router.get("/profile")
def get_profile(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token")
):
    user = None
    if x_session_token and x_session_token.strip():
        user = db.get_user_by_token(x_session_token.strip())
        
    if not user and x_user_id and x_user_id.strip():
        try:
            user = db.get_user_by_id(int(x_user_id.strip()))
        except ValueError:
            pass
            
    if not user:
        return {"logged_in": False, "user": None}
    return {"logged_in": True, "user": user}

@router.post("/profile")
def save_profile(
    profile: ProfileSchema, 
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token")
):
    if not profile.name.strip():
        raise HTTPException(status_code=400, detail="Name cannot be empty.")
    
    user = None
    if x_session_token and x_session_token.strip():
        user = db.get_user_by_token(x_session_token.strip())

    if not user and x_user_id and x_user_id.strip():
        try:
            user = db.get_user_by_id(int(x_user_id.strip()))
        except ValueError:
            pass
            
    if user:
        db.update_user(user['id'], profile.name.strip(), profile.age, profile.occupation.strip())
        user_id = user['id']
    else:
        user_id = db.create_user(profile.name.strip(), profile.age, profile.occupation.strip())
    
    updated_user = db.get_user_by_id(user_id)
    return {
        "status": "success", 
        "message": "Profile saved successfully.", 
        "user": updated_user,
        "session_token": updated_user.get("session_token")
    }

@router.delete("/profile/{user_id}")
def delete_profile(user_id: int, current_user_id: int = Depends(get_current_user_id)):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this profile.")
        
    existing_user = db.get_user_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    db.delete_user_profile(user_id)
    return {"status": "success", "message": "Profile and all associated data deleted."}

@router.delete("/my-data")
def delete_my_data(current_user_id: int = Depends(get_current_user_id)):
    """Permanent deletion of all data associated with the authenticated user."""
    db.delete_user_profile(current_user_id)
    return {
        "status": "success", 
        "message": "All your profile records, conversations, mood logs, and plans have been permanently erased."
    }

@router.get("/export/{user_id}")
def export_data(user_id: int, current_user_id: int = Depends(get_current_user_id)):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this data.")
        
    existing_user = db.get_user_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    data = db.export_user_data(user_id)
    if not data:
        raise HTTPException(status_code=404, detail="No data available to export.")
    return data

@router.get("/privacy-notice")
def get_privacy_notice():
    """Returns the CalmMind AI privacy notice explaining data retention and user rights."""
    return {
        "title": "CalmMind AI Privacy Policy & Notice",
        "scope": "Personal wellness and conversational mindfulness companion",
        "data_collected": [
            "User Profile: Chosen display name, age, and occupation",
            "Conversations: Dialogue transcripts for contextual companion memory",
            "Mood Logs: Self-reported stress, anxiety, energy, and sleep metrics",
            "Wellness Plans: Micro-goals and habit tracking progress",
            "Bookmarked Guidance: Saved companion insights and exercises"
        ],
        "data_storage": "Stored securely in your private session database partition.",
        "third_party_sharing": "Zero third-party monetization or ad tracking. Anonymized dialogue queries are sent securely to Groq inference API.",
        "user_control": "You may export your complete data or trigger a permanent 'Delete All My Data' purge at any time."
    }
