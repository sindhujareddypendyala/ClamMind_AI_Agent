import json
from typing import Optional
import database.db_manager as db
from services.gemini_service import call_gemini

STATE_TRACKER_PROMPT = """You are the Conversation State Tracker for CalmMind AI.
Analyze the conversation state (topic, emotion, and stage) based on the latest user message, previous state, and recent history.

Respond ONLY with raw JSON containing exactly these keys:
{
  "current_topic": "e.g. interview, exams, work, sleep, or general",
  "current_emotion": "e.g. nervous, anxious, stressed, sad, happy, neutral, burnout",
  "conversation_stage": 1
}
"""


def update_conversation_state(
    conversation_id: int,
    user_message: str,
    recent_history_str: str,
    user_id: Optional[int] = None,
):
    prev_state = db.get_conversation_state(conversation_id)
    prev_topic = prev_state["current_topic"] if prev_state else "general"
    prev_emotion = prev_state["current_emotion"] if prev_state else "neutral"
    prev_stage = prev_state["conversation_stage"] if prev_state else 1

    user_prompt = f"""
Previous State:
- Topic: {prev_topic}
- Emotion: {prev_emotion}
- Stage: {prev_stage}

Recent Conversation History:
{recent_history_str}

Latest User Message: <user_input>{user_message}</user_input>
"""
    try:
        response = call_gemini(
            STATE_TRACKER_PROMPT,
            user_prompt,
            temperature=0.1,
            json_mode=True,
            max_tokens=60,
            agent_name="state_tracker",
            user_id=user_id,
        )
        if not response or response.startswith("Error"):
            raise ValueError("State tracker LLM unavailable")
        state_data = json.loads(response)

        current_topic = str(state_data.get("current_topic", prev_topic))[:150]
        current_emotion = str(state_data.get("current_emotion", prev_emotion))[:50]
        conversation_stage = int(state_data.get("conversation_stage", prev_stage))

        db.save_conversation_state(conversation_id, current_topic, current_emotion, conversation_stage)
        return {
            "current_topic": current_topic,
            "current_emotion": current_emotion,
            "conversation_stage": conversation_stage,
        }
    except Exception:
        return {
            "current_topic": prev_topic,
            "current_emotion": prev_emotion,
            "conversation_stage": prev_stage,
        }
