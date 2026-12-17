from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends, Request, Response
from pydantic import BaseModel, Field

import database.db_manager as db
from services.agent_pipeline import run_agent_pipeline_async
from utils.auth import get_current_user_id
from utils.limiter import limiter, get_user_or_ip_key

router = APIRouter()


class ConversationCreateSchema(BaseModel):
    title: Optional[str] = Field(None, max_length=200)


class ConversationRenameSchema(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class MessageCreateSchema(BaseModel):
    conversation_id: Optional[int] = Field(None, ge=1)
    message: str = Field(..., min_length=1, max_length=5000)


def _auto_title_from_message(text: str, max_len: int = 40) -> str:
    clean = " ".join(text.strip().split())
    if not clean:
        return f"Session - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    if len(clean) <= max_len:
        return clean
    truncated = clean[:max_len].rsplit(" ", 1)[0]
    if not truncated or len(truncated) < 12:
        truncated = clean[:max_len]
    return f"{truncated}..."


@router.get("/conversations")
def get_conversations(
    response: Response,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(get_current_user_id),
):
    """Paginated list of saved chat sessions scoped strictly to the authenticated user."""
    total = db.count_conversations(user_id)
    sessions = db.get_conversations(user_id, limit=limit, offset=offset)
    has_more = (offset + len(sessions)) < total
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Has-More"] = "true" if has_more else "false"
    return sessions


@router.post("/conversations")
def create_conversation(
    data: ConversationCreateSchema,
    user_id: int = Depends(get_current_user_id),
):
    """Create a new chat session for the authenticated user."""
    title = data.title.strip() if data.title and data.title.strip() else "New Chat"
    conv_id = db.create_conversation(user_id, title)
    conv = db.get_conversation(conv_id)
    return {"status": "success", "conversation": conv}


@router.delete("/conversations/{id}")
def delete_conversation(id: int, user_id: int = Depends(get_current_user_id)):
    """Delete a chat session owned by the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this conversation.")

    db.delete_conversation(id)
    return {"status": "success", "message": "Conversation deleted successfully."}


@router.post("/conversations/{id}/rename")
def rename_conversation(
    id: int,
    data: ConversationRenameSchema,
    user_id: int = Depends(get_current_user_id),
):
    """Rename a chat session owned by the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to rename this conversation.")

    if not data.title.strip():
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    db.rename_conversation(id, data.title.strip())
    return {"status": "success", "message": "Conversation renamed successfully."}


@router.post("/conversations/{id}/pin")
def pin_conversation(id: int, user_id: int = Depends(get_current_user_id)):
    """Pin or unpin a chat session owned by the authenticated user."""
    conv = db.get_conversation(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to pin this conversation.")

    pinned_now = db.toggle_pin_conversation(id)
    state = "pinned" if pinned_now else "unpinned"
    return {
        "status": "success",
        "message": f"Conversation {state} successfully.",
        "pinned": pinned_now,
    }


@router.get("/messages")
def get_messages(
    conversation_id: int = Query(..., alias="conversation_id", ge=1),
    user_id: int = Depends(get_current_user_id),
):
    """Retrieve persisted messages for an authenticated user's chat session."""
    conv = db.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this conversation.")

    return db.get_conversation_messages(conversation_id)


@router.post("/message")
@limiter.limit("30/minute", key_func=get_user_or_ip_key)
async def send_message(
    request: Request,
    data: MessageCreateSchema,
    user_id: int = Depends(get_current_user_id),
):
    """
    Processes a chat message through the async multi-agent pipeline for the authenticated user.
    Auto-titles new sessions from the first user message (~40 chars).
    Does NOT log mood/emotion stats for off-topic or crisis messages.
    Does NOT save assistant error messages to DB if the LLM fails after retry.
    """
    clean_msg = data.message.strip()
    if not clean_msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    conv_id = data.conversation_id
    if not conv_id:
        conv_id = db.create_conversation(user_id, _auto_title_from_message(clean_msg))
    else:
        conv = db.get_conversation(conv_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conv["user_id"] != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to message in this conversation.")
        existing_msgs = db.get_conversation_messages(conv_id)
        if not existing_msgs and (
            conv["title"].startswith("New Chat") or conv["title"].startswith("Session -")
        ):
            db.rename_conversation(conv_id, _auto_title_from_message(clean_msg))

    db.add_message(conv_id, "user", clean_msg)
    pipeline_res = await run_agent_pipeline_async(
        user_id=user_id, conversation_id=conv_id, user_message=clean_msg
    )

    is_blocked = bool(pipeline_res.get("blocked", False))
    is_crisis = bool(pipeline_res.get("is_crisis", False))
    is_llm_error = bool(pipeline_res.get("llm_error", False))

    if is_llm_error:
        # Do NOT pollute DB assistant history with transient connection failures
        return {
            "status": "error",
            "response": pipeline_res,
            "stage": pipeline_res.get("stage"),
            "known_facts": pipeline_res.get("known_facts"),
            "conversation_id": conv_id,
        }

    if is_blocked or is_crisis:
        db.add_message(conv_id, "assistant", pipeline_res["content"], emotion=None)
    else:
        detected_emotion = (pipeline_res.get("emotion") or "neutral").lower()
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

        score_mapping = {
            "positive": 100,
            "neutral": 70,
            "stress": 50,
            "anxiety": 40,
            "sadness": 40,
            "burnout": 30,
        }
        wellness_score = score_mapping.get(norm_emotion, 70)
        db.add_message(conv_id, "assistant", pipeline_res["content"], emotion=norm_emotion)
        db.log_auto_mood(user_id, conv_id, norm_emotion, wellness_score)

    return {
        "status": "success",
        "response": pipeline_res,
        "stage": pipeline_res.get("stage"),
        "known_facts": pipeline_res.get("known_facts"),
        "conversation_id": conv_id,
    }
