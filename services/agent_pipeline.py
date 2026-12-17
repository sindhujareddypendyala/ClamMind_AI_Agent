import asyncio
import json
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
from services.agents.intake_agent import run_intake, resolve_intake_stage
from services.gemini_service import call_gemini
from utils.logging_config import app_logger

LLM_UNAVAILABLE_MESSAGE = "I'm having trouble connecting, please try again."

_EMPTY_FACTS = {
    "cause": None,
    "duration": None,
    "intensity": None,
    "impact": None,
    "tried": None,
}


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
    intake_stage: str = "listen"
    known_facts: Dict[str, Any] = field(default_factory=lambda: dict(_EMPTY_FACTS))
    missing_facts: List[str] = field(default_factory=lambda: list(_EMPTY_FACTS.keys()))
    next_question: Optional[str] = None
    prev_questions_asked: int = 0
    memory_context: str = "No previous context available."
    mood_context: str = "Recent mood history unavailable."
    therapist_guidance: str = "Offer warm validation and mirror what the user shared without inventing causes."
    recommendations: Dict[str, Any] = field(default_factory=lambda: {
        "breathing_exercise": "Box Breathing",
        "wellness_exercise": "Grounding Exercise",
        "wellness_plan_type": "Stress Recovery Plan",
        "tailored_techniques": [],
        "explanation": "Tailored coping suggestions.",
    })
    history_messages: List[Dict[str, str]] = field(default_factory=list)


def _load_prior_history(conversation_id: Optional[int], current_user_message: str, max_messages: int = 20) -> List[Dict[str, str]]:
    """
    Loads up to `max_messages` (10 turns) of prior DB turns for the session,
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


def _safe_run_intake(state: PipelineState) -> Dict[str, Any]:
    try:
        return run_intake(
            state.user_message,
            recent_history=state.history_messages[-12:],
            conversation_id=state.conversation_id,
            user_id=state.user_id,
        )
    except Exception:
        prev = db.get_intake_state(state.conversation_id) if state.conversation_id else {}
        facts = {k: prev.get(k) for k in _EMPTY_FACTS}
        return {
            "known_facts": facts,
            "missing_facts": [k for k, v in facts.items() if v is None],
            "stage": "explore",
            "next_question": None,
            "prev_questions_asked": int(prev.get("questions_asked", 0) or 0),
            "parse_failed": True,
        }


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
        return get_recommendations(state.user_id, state.emotion, known_facts=state.known_facts)
    except Exception:
        return state.recommendations


def _safe_therapist_guidance(state: PipelineState) -> str:
    try:
        return generate_therapeutic_guidance(
            state.user_message,
            state.emotion,
            state.memory_context,
            user_id=state.user_id,
            stage=state.intake_stage,
            known_facts=state.known_facts,
            missing_facts=state.missing_facts,
            next_question=state.next_question,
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
    1. Load up to 10 prior DB turns for the session.
    2. Domain Guard (wellbeing | crisis | off_topic):
       - crisis -> immediate helpline response (Tele-MANAS 14416, 112); skips intake & other agents
       - off_topic -> short polite redirect with no exercise buttons; skips intake & other agents
    3. Concurrent gather via asyncio.gather: Emotion Detection + Intake Agent + Memory + Mood History.
    4. Resolve Intake Stage ('listen' | 'explore' | 'support' | 'natural').
    5. Run Therapist Guidance (and Recommendation Agent ONLY in 'support' stage).
    6. Multi-turn Groq Synthesis with stage rules + known_facts + missing_facts + last 8-10 turns.
    7. Persist merged intake facts & stage in conversation_states (only when LLM succeeds).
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
        _load_prior_history, conversation_id, state.user_message, 20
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
            "stage": "crisis",
            "known_facts": dict(_EMPTY_FACTS),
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
            "stage": "off_topic",
            "known_facts": dict(_EMPTY_FACTS),
            "exercises": None,
            "plan": None,
            "blocked": True,
            "is_crisis": False,
            "llm_error": False,
        }

    # 2. Run Emotion Detection + Intake Agent + Memory + Mood History concurrently
    emotion_res, intake_res, memory_res, mood_res = await asyncio.gather(
        asyncio.to_thread(_safe_detect_emotion, state),
        asyncio.to_thread(_safe_run_intake, state),
        asyncio.to_thread(_safe_gather_memory, state),
        asyncio.to_thread(_safe_mood_context, state),
    )
    state.emotion = emotion_res
    state.memory_context = memory_res
    state.mood_context = mood_res
    state.known_facts = intake_res.get("known_facts") or dict(_EMPTY_FACTS)
    state.missing_facts = intake_res.get("missing_facts") or []
    state.next_question = intake_res.get("next_question")
    state.prev_questions_asked = int(intake_res.get("prev_questions_asked", 0) or 0)
    state.intake_stage = resolve_intake_stage(state.emotion, state.user_message, intake_res)

    # 3. Therapist guidance + cause-matched Recommendations (LLM therapist call in support stage; deterministic stage pacing in listen/explore/natural to save latency & quota)
    if state.intake_stage == "support":
        recs_res, guidance_res = await asyncio.gather(
            asyncio.to_thread(_safe_recommendations, state),
            asyncio.to_thread(_safe_therapist_guidance, state),
        )
        state.recommendations = recs_res
        state.therapist_guidance = guidance_res
    elif state.intake_stage == "listen":
        state.therapist_guidance = (
            "Write one short validating sentence acknowledging the emotion, then ask one open question about what is behind it. "
            "No exercises, no advice, and never invent a cause."
        )
    elif state.intake_stage == "explore":
        cause_txt = state.known_facts.get("cause") or "what they shared"
        state.therapist_guidance = (
            f"Reflect '{cause_txt}' in the user's own words and ask one focused follow-up from missing_facts. "
            "Do not give a list of techniques yet."
        )
    else:
        state.therapist_guidance = "Reply warmly and concisely to their greeting or positive update."

    # 4. Build Stage-Aware System Prompt + Multi-turn DB History + New User Message
    name_context = (
        f"User's name: {state.user_name} (use sparingly, only when natural)."
        if state.user_name and state.user_name.lower() != "guest"
        else "User's name: unknown."
    )

    if state.intake_stage == "support":
        techniques = state.recommendations.get("tailored_techniques") or []
        tech_lines = "\n".join(f"  - {t}" for t in techniques) if techniques else "  - Offer 1-2 gentle grounding options fitted to their situation."
        support_block = f"""TAILORED SUPPORT OPTIONS (offer 1-2 fitted to this specific situation with a 1-line reason each, then ask if it helps):
{tech_lines}
- Matching Breathing Option: {state.recommendations.get('breathing_exercise', 'Box Breathing')}
- Matching Plan Option: {state.recommendations.get('wellness_plan_type', 'Stress Recovery Plan')}"""
    elif state.intake_stage in ("listen", "explore"):
        support_block = (
            "STAGE RESTRICTION: Do NOT offer breathing exercises, meditation techniques, coping tips, or numbered/bullet lists yet. "
            "Focus strictly on empathy and asking ONE gentle question without repeating already known facts or inventing unstated causes."
        )
    else:
        support_block = "STAGE: natural conversation / greeting. Reply warmly and concisely without intake interrogation or exercise lists."

    system_prompt = f"""{SYNTHESIS_PROMPT}

INTAKE STATE (STRICTLY VERIFIED FACTS):
- Active Stage: {state.intake_stage}
- known_facts (JSON): {json.dumps(state.known_facts)}
- missing_facts: {json.dumps(state.missing_facts)}
- Suggested next question (optional guide): {state.next_question or "None"}

USER CONTEXT:
- {name_context}
- Detected Emotion: {state.emotion}
- {state.mood_context}

THERAPIST GUIDANCE:
{state.therapist_guidance}

{support_block}
"""

    try:
        final_response = await asyncio.to_thread(
            call_gemini,
            system_prompt,
            state.user_message,
            0.55,
            False,
            320,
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
            "stage": state.intake_stage,
            "known_facts": state.known_facts,
            "exercises": None,
            "plan": None,
            "blocked": False,
            "is_crisis": False,
            "llm_error": True,
        }

    # 5. Persist merged intake facts & stage in conversation_states
    if state.conversation_id:
        try:
            next_q_count = state.prev_questions_asked + (1 if state.intake_stage in ("listen", "explore") else 0)
            await asyncio.to_thread(
                db.save_intake_state,
                state.conversation_id,
                {
                    **state.known_facts,
                    "emotion": state.emotion,
                    "stage": state.intake_stage,
                    "questions_asked": next_q_count,
                },
            )
        except Exception:
            pass

    show_buttons = state.intake_stage == "support"
    return {
        "content": final_response.strip(),
        "emotion": state.emotion,
        "stage": state.intake_stage,
        "known_facts": state.known_facts,
        "exercises": (
            {
                "breathing": state.recommendations["breathing_exercise"],
                "wellness": state.recommendations["wellness_exercise"],
            }
            if show_buttons
            else None
        ),
        "plan": state.recommendations["wellness_plan_type"] if show_buttons else None,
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
