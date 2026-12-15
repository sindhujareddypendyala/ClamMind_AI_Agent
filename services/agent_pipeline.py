import asyncio
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

import database.db_manager as db
from agents.crisis_detector import log_risk_event
from agents.domain_guard import classify_domain, BLOCK_RESPONSE
from agents.emotion_detector import detect_emotion
from agents.memory_manager import get_context_memory
from agents.mood_prediction_agent import get_mood_pipeline_context
from agents.recommendation_agent import get_recommendations
from agents.therapist_agent import generate_therapeutic_guidance
from config.crisis_config import format_crisis_response
from prompts.templates import SYNTHESIS_PROMPT
from services.gemini_service import call_gemini
from utils.logging_config import app_logger

LLM_UNAVAILABLE_MESSAGE = "I'm having trouble connecting, please try again."


@dataclass
class PipelineState:
    """Shared mutable state passed across agents in a single pipeline run."""
    user_id: Optional[int]
    conversation_id: Optional[int]
    user_message: str
    user_name: str = ""
    domain_label: str = "wellbeing"
    risk_level: str = "none"
    emotion: str = "neutral"
    memory_context: str = "No previous context available."
    mood_context: str = "Recent mood history unavailable."
    therapist_guidance: str = "Offer warm, active listening and gentle grounding support."
    recommendations: Dict[str, Any] = field(default_factory=lambda: {
        "breathing_exercise": "Box Breathing",
        "wellness_exercise": "Grounding Exercise",
        "wellness_plan_type": "Stress Recovery Plan",
        "explanation": "Gentle baseline exercises for emotional grounding.",
    })
    history_messages: List[Dict[str, str]] = field(default_factory=list)


def _load_prior_history(conversation_id: Optional[int], current_user_message: str, max_messages: int = 18) -> List[Dict[str, str]]:
    """
    Loads up to `max_messages` (9 turns) of prior DB turns for the session,
    stripping a trailing duplicate of the just-saved current user message if present.
    """
    if not conversation_id:
        return []
    try:
        rows = db.get_conversation_messages(conversation_id)
        if not rows:
            return []
        if rows[-1].get("role") == "user" and (rows[-1].get("content") or "").strip() == current_user_message.strip():
            rows = rows[:-1]
        trimmed = rows[-max_messages:] if len(rows) > max_messages else rows
        return [{"role": m["role"], "content": m["content"]} for m in trimmed if m.get("role") in ("user", "assistant")]
    except Exception:
        return []


def _safe_detect_emotion(state: PipelineState) -> str:
    try:
        return detect_emotion(state.user_message, user_id=state.user_id)
    except Exception:
        return "neutral"


def _safe_gather_memory(state: PipelineState) -> str:
    if not state.user_id:
        return "No previous context available."
    try:
        return get_context_memory(state.user_id, state.conversation_id, num_messages=10)
    except Exception:
        return "No previous context available."


def _safe_mood_context(state: PipelineState) -> str:
    if not state.user_id:
        return "Mood History: No mood entries yet."
    try:
        return get_mood_pipeline_context(state.user_id)
    except Exception:
        return "Recent mood history unavailable."


def _safe_recommendations(state: PipelineState) -> Dict[str, Any]:
    try:
        return get_recommendations(state.user_id, state.emotion)
    except Exception:
        return state.recommendations


def _safe_therapist_guidance(state: PipelineState) -> str:
    try:
        return generate_therapeutic_guidance(
            state.user_message,
            state.emotion,
            state.memory_context,
            user_id=state.user_id,
        )
    except Exception:
        return state.therapist_guidance


async def run_agent_pipeline_async(
    user_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    user_message: str = "",
) -> Dict[str, Any]:
    """
    Async Multi-Agent Pipeline:
    1. Load prior session turns (last 2 turns for Domain Guard, up to 9 turns for synthesis).
    2. Domain Guard (wellbeing | crisis | off_topic):
       - crisis -> immediate helpline response (Tele-MANAS 14416, 112), skips other agents
       - off_topic -> short polite redirect with no exercise buttons, skips other agents
    3. Emotion Detection, Memory Assembly, and Mood Trend Summary in parallel via asyncio.gather.
    4. Recommendations & Therapist Guidance via asyncio.gather using shared PipelineState.
    5. Response Synthesis using proper multi-turn messages (system + DB history + new user message).
       On LLM failure after retry, returns clearly labeled connection error (never a fake canned reply).
    """
    state = PipelineState(
        user_id=user_id,
        conversation_id=conversation_id,
        user_message=user_message.strip(),
    )

    if user_id:
        try:
            u = db.get_user_by_id(user_id)
            if u:
                state.user_name = (u.get("name") or "").strip()
        except Exception:
            pass

    state.history_messages = await asyncio.to_thread(
        _load_prior_history, conversation_id, state.user_message, 18
    )

    # 1. Domain Guard (Crisis -> Off-topic -> Wellbeing) with last 2 turns context
    guard_result = await asyncio.to_thread(
        classify_domain,
        state.user_message,
        state.history_messages[-4:],
        state.user_id,
    )
    state.domain_label = guard_result["label"]
    state.risk_level = guard_result.get("risk_level", "none")

    if state.domain_label == "crisis":
        log_risk_event(state.user_id, state.risk_level or "elevated", guard_result.get("source", "domain_guard"))
        return {
            "content": format_crisis_response(state.risk_level or "elevated", state.user_name),
            "emotion": "crisis",
            "exercises": None,
            "plan": None,
            "blocked": False,
            "is_crisis": True,
            "risk_level": state.risk_level or "elevated",
            "llm_error": False,
        }

    if state.domain_label == "off_topic":
        return {
            "content": BLOCK_RESPONSE,
            "emotion": "neutral",
            "exercises": None,
            "plan": None,
            "blocked": True,
            "is_crisis": False,
            "llm_error": False,
        }

    # 2. Run Emotion Detection, Memory Assembly, and Mood Trend in parallel
    emotion_res, memory_res, mood_res = await asyncio.gather(
        asyncio.to_thread(_safe_detect_emotion, state),
        asyncio.to_thread(_safe_gather_memory, state),
        asyncio.to_thread(_safe_mood_context, state),
    )
    state.emotion = emotion_res
    state.memory_context = memory_res
    state.mood_context = mood_res

    # 3. Run Recommendations and Therapist Guidance in parallel using updated state
    recs_res, guidance_res = await asyncio.gather(
        asyncio.to_thread(_safe_recommendations, state),
        asyncio.to_thread(_safe_therapist_guidance, state),
    )
    state.recommendations = recs_res
    state.therapist_guidance = guidance_res

    # 4. Build System Prompt + Multi-turn DB History + New User Message
    name_context = (
        f"User's name: {state.user_name} (use sparingly, only when natural)."
        if state.user_name and state.user_name.lower() != "guest"
        else "User's name: unknown."
    )
    system_prompt = f"""{SYNTHESIS_PROMPT}

USER CONTEXT:
- {name_context}
- Detected Emotion: {state.emotion}
- {state.mood_context}

THERAPIST GUIDANCE:
{state.therapist_guidance}

RECOMMENDED SUPPORT OPTIONS (mention naturally only when relevant):
- Breathing Exercise: {state.recommendations.get('breathing_exercise', 'Box Breathing')}
- Wellness Exercise: {state.recommendations.get('wellness_exercise', 'Grounding Exercise')}
- Plan: {state.recommendations.get('wellness_plan_type', 'Stress Recovery Plan')}
"""

    try:
        final_response = await asyncio.to_thread(
            call_gemini,
            system_prompt,
            state.user_message,
            0.6,
            False,
            220,
            state.history_messages,
            "synthesis",
            state.user_id,
        )
        if not final_response or final_response.startswith("Error") or "Error communicating with Groq API" in final_response:
            raise ValueError("LLM_UNAVAILABLE")
    except Exception as e:
        app_logger.warning(f'{{"event":"synthesis_failed","user_id":{state.user_id or "null"},"error_type":"{type(e).__name__}"}}')
        return {
            "content": LLM_UNAVAILABLE_MESSAGE,
            "emotion": state.emotion,
            "exercises": None,
            "plan": None,
            "blocked": False,
            "is_crisis": False,
            "llm_error": True,
        }

    # 5. Update active conversation state metadata in DB
    if state.user_id and state.conversation_id:
        try:
            from agents.state_tracker_agent import update_conversation_state
            hist_str = "\n".join(
                f"{'User' if m['role'] == 'user' else 'Companion'}: {m['content']}"
                for m in state.history_messages[-4:]
            )
            await asyncio.to_thread(
                update_conversation_state,
                state.conversation_id,
                state.user_message,
                hist_str,
                state.user_id,
            )
        except Exception:
            pass

    return {
        "content": final_response.strip(),
        "emotion": state.emotion,
        "exercises": {
            "breathing": state.recommendations["breathing_exercise"],
            "wellness": state.recommendations["wellness_exercise"],
        },
        "plan": state.recommendations["wellness_plan_type"],
        "blocked": False,
        "is_crisis": False,
        "llm_error": False,
    }


def run_agent_pipeline(
    user_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    user_message: str = "",
    guest_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Synchronous convenience wrapper around run_agent_pipeline_async."""
    return asyncio.run(
        run_agent_pipeline_async(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=user_message,
        )
    )
