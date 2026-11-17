from fastapi import APIRouter, HTTPException, Query, Header, Depends, Request
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

import database.db_manager as db
from services.agent_pipeline import run_agent_pipeline
from services.guest_session_manager import guest_store
from utils.limiter import limiter
from utils.auth import get_current_user_optional, get_current_user_id

router = APIRouter()

class ConversationCreateSchema(BaseModel):
    title: Optional[str] = Field(None, max_length=200)

class ConversationRenameSchema(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)

class MessageCreateSchema(BaseModel):
    conversation_id: Optional[int] = Field(None)
    message: str = Field(..., min_length=1, max_length=5000)


@router.get("/conversations")
def get_conversations(user_id: int = Depends(get_current_user_id)):
    """List all saved conversations for the authenticated user. Guests receive 401."""
    return db.get_conversations(user_id)


@router.post("/conversations")
def create_conversation(data: ConversationCreateSchema, user_id: int = Depends(get_current_user_id)):
    """Create a new conversation session for the authenticated user."""
    title = data.title
    if not title:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        title = f"Session - {now_str}"
        
    conv_id = db.create_conversation(user_id, title)
    conv = db.get_conversation(conv_id)
    return {"status": "success", "conversation": conv}


@router.delete("/conversations/{id}")
def delete_conversation(id: int, user_id: int = Depends(get_current_user_id)):
    """Delete a conversation belonging to the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv['user_id'] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this conversation.")
        
    db.delete_conversation(id)
    return {"status": "success", "message": "Conversation deleted successfully."}


@router.post("/conversations/{id}/rename")
def rename_conversation(id: int, data: ConversationRenameSchema, user_id: int = Depends(get_current_user_id)):
    """Rename a conversation owned by the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv['user_id'] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to rename this conversation.")
        
    if not data.title.strip():
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    db.rename_conversation(id, data.title.strip())
    return {"status": "success", "message": "Conversation renamed successfully."}


@router.post("/conversations/{id}/pin")
def pin_conversation(id: int, user_id: int = Depends(get_current_user_id)):
    """Pin or unpin a conversation owned by the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv['user_id'] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to pin this conversation.")
        
    conn = db.get_db_connection()
    row = conn.execute("SELECT * FROM conversations WHERE id = ?", (id,)).fetchone()
    current_pin = 0
    try:
        current_pin = row['pinned']
    except IndexError:
        conn.execute("ALTER TABLE conversations ADD COLUMN pinned INTEGER DEFAULT 0")
        conn.commit()
        row = conn.execute("SELECT * FROM conversations WHERE id = ?", (id,)).fetchone()
        current_pin = row['pinned']
        
    new_pin = 1 if current_pin == 0 else 0
    conn.execute("UPDATE conversations SET pinned = ? WHERE id = ?", (new_pin, id))
    conn.commit()
    conn.close()
    
    state = "pinned" if new_pin == 1 else "unpinned"
    return {"status": "success", "message": f"Conversation {state} successfully.", "pinned": new_pin == 1}


@router.get("/messages")
def get_messages(
    conversation_id: Optional[int] = Query(None, alias="conversation_id"),
    user: Dict[str, Any] = Depends(get_current_user_optional)
):
    """
    Returns messages:
    - For guests: in-memory messages from the active guest session.
    - For registered users: persisted messages from the specified conversation.
    """
    if user.get("is_guest"):
        guest_sid = user.get("guest_session_id")
        return guest_store.get_messages(guest_sid)

    if not conversation_id:
        raise HTTPException(status_code=400, detail="conversation_id parameter is required for logged-in users.")

    conv = db.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv['user_id'] != user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to access this conversation.")
        
    return db.get_conversation_messages(conversation_id)


@router.post("/message")
@limiter.limit("30/minute")
def send_message(
    request: Request,
    data: MessageCreateSchema,
    user: Dict[str, Any] = Depends(get_current_user_optional)
):
    """
    Dispatches a chat message to the Multi-Agent pipeline:
    - Guests: Context kept in memory only; zero database writes; crisis hotline 100% accessible.
    - Registered users: Message history, state, and auto-mood metrics persisted to SQLite.
    """
    clean_msg = data.message.strip()
    if not clean_msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    # 1. GUEST MODE
    if user.get("is_guest"):
        guest_sid = user.get("guest_session_id")
        # Save to memory store
        guest_store.add_message(guest_sid, "user", clean_msg)
        # Execute pipeline without DB writes
        pipeline_res = run_agent_pipeline(
            user_id=None,
            conversation_id=None,
            user_message=clean_msg,
            guest_session_id=guest_sid
        )
        # Save assistant response to memory store
        guest_store.add_message(guest_sid, "assistant", pipeline_res["content"])

        return {
            "status": "success",
            "response": pipeline_res,
            "guest_session_id": guest_sid
        }

    # 2. REGISTERED USER MODE
    user_id = user["id"]
    conv_id = data.conversation_id
    if not conv_id:
        # Create a session if not provided
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        conv_id = db.create_conversation(user_id, f"Session - {now_str}")
    else:
        conv = db.get_conversation(conv_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conv['user_id'] != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to message in this conversation.")

    db.add_message(conv_id, "user", clean_msg)
    pipeline_res = run_agent_pipeline(user_id, conv_id, clean_msg)
    db.add_message(conv_id, "assistant", pipeline_res["content"])
    
    # Auto-log detected emotion and mapped wellness score in DB
    detected_emotion = pipeline_res.get("emotion", "neutral").lower()
    
    norm_emotion = "neutral"
    if detected_emotion in ["happy", "calm", "positive"]:
        norm_emotion = "positive"
    elif detected_emotion in ["stressed", "overwhelmed", "stress"]:
        norm_emotion = "stress"
    elif detected_emotion in ["anxious", "overthinking", "anxiety", "angry"]:
        norm_emotion = "anxiety"
    elif detected_emotion in ["sad", "lonely", "sadness"]:
        norm_emotion = "sadness"
    elif detected_emotion in ["burnout", "tired"]:
        norm_emotion = "burnout"
    elif detected_emotion in ["crisis"]:
        norm_emotion = "crisis"
    else:
        norm_emotion = "neutral"

    score_mapping = {
        "positive": 100,
        "neutral": 70,
        "stress": 50,
        "anxiety": 40,
        "sadness": 40,
        "burnout": 30,
        "crisis": 20
    }
    wellness_score = score_mapping.get(norm_emotion, 70)
    db.log_auto_mood(user_id, conv_id, norm_emotion, wellness_score)
    
    return {
        "status": "success",
        "response": pipeline_res,
        "conversation_id": conv_id
    }
