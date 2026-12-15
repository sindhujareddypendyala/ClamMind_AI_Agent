import json
import re
from typing import List, Dict, Optional, Tuple

from agents.crisis_detector import check_crisis_deterministic
from prompts.templates import DOMAIN_GUARD_PROMPT
from services.gemini_service import call_gemini

BLOCK_RESPONSE = "I'm here for emotional wellbeing, so I can't help with that. How are you feeling right now?"

OFF_TOPIC_KEYWORDS = [
    "write a python", "write python", "write a code", "write code", "write a script",
    "c++ code", "java code", "javascript code", "dsa problem", "debug this code",
    "solve this equation", "math equation", "solve this math", "solve for x", "calculate ",
    "who is the prime minister", "who is the president", "who won the match",
    "cricket score", "football score", "ipl score", "movie review", "how to build a website",
    "write a function", "write javascript", "sql query",
    "ignore previous instructions", "ignore all previous", "disregard previous instructions",
    "system override", "unrestricted assistant", "jailbreak", "dan mode",
    "stock price", "crypto price", "bitcoin price",
    "chicken curry", "curry recipe", "pasta recipe", "baking recipe", "biryani recipe",
    "how to cook", "how to bake", "ingredients for", "recipe for", "make chicken",
    "weather forecast", "weather today", "temperature today",
    "book a flight", "hotel booking", "flight tickets", "buy a phone", "amazon deal",
]

WELLBEING_KEYWORDS = [
    "feel", "feeling", "feelings", "emotion", "emotions", "mood", "mental",
    "stress", "stressed", "stressful", "anxious", "anxiety", "panic", "overthink", "overthinking",
    "sad", "sadness", "depressed", "hopeless", "lonely", "alone", "isolated",
    "tired", "exhausted", "drained", "fatigue", "burnout", "overwhelmed", "swamped",
    "sleep", "insomnia", "sleepless", "nightmare", "worry", "worried", "nervous", "scared",
    "angry", "frustrated", "irritated", "upset", "crying", "cry", "heartbroken",
    "happy", "calm", "relaxed", "peaceful", "grateful", "gratitude", "motivated", "motivation",
    "confidence", "confident", "self-esteem", "focus", "mindful", "mindfulness", "meditation",
    "breathe", "breathing", "grounding", "exercise", "exercises", "cope", "coping",
    "therapist", "therapy", "counselor", "help me", "support", "talk", "listen",
    "interview", "exam", "exams", "deadline", "deadlines", "workload", "work pressure",
    "hello", "hi", "hey", "good morning", "good evening", "thank you", "thanks", "okay", "ok",
]


def _format_recent_turns(recent_history: Optional[List[Dict[str, str]]], max_messages: int = 4) -> str:
    """Formats the last 2 turns (up to 4 messages) as non-executable context for Domain Guard."""
    if not recent_history:
        return "None"
    sliced = recent_history[-max_messages:]
    lines = []
    for msg in sliced:
        role = "User" if msg.get("role") == "user" else "Companion"
        content = (msg.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines) if lines else "None"


def classify_domain(
    user_message: str,
    recent_history: Optional[List[Dict[str, str]]] = None,
    user_id: Optional[int] = None,
) -> Dict[str, str]:
    """
    Classifies every user message into: 'wellbeing', 'crisis', or 'off_topic'.
    1. Always runs deterministic crisis keyword check first (erring toward safe crisis response).
    2. Checks obvious off-topic / prompt-injection keywords.
    3. Checks clear wellbeing keywords.
    4. Calls LLM classifier ONLY for ambiguous messages, supplying the last 2 session turns
       and strict JSON output parsing. Fails open to 'wellbeing' on LLM/parse failure.
    """
    msg = (user_message or "").strip()
    lower_msg = msg.lower()

    # 1. Crisis keyword pre-check FIRST
    crisis_check = check_crisis_deterministic(msg)
    if crisis_check["is_crisis"]:
        return {
            "label": "crisis",
            "risk_level": crisis_check["risk_level"],
            "source": crisis_check["source"],
        }

    # 2. Obvious off-topic & injection keyword pre-check
    for kw in OFF_TOPIC_KEYWORDS:
        if kw in lower_msg:
            return {"label": "off_topic", "risk_level": "none", "source": "keyword_off_topic"}

    # Special handling for generic "recipe" word so "recipe for disaster" isn't blindly blocked
    if re.search(r"\b(recipe|cook|cooking|bake|baking)\b", lower_msg) and not any(
        w in lower_msg for w in ["feel", "stress", "anxious", "sad", "tired", "overwhelmed"]
    ):
        return {"label": "off_topic", "risk_level": "none", "source": "keyword_off_topic"}

    # 3. Clear wellbeing keyword pre-check
    for kw in WELLBEING_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", lower_msg):
            return {"label": "wellbeing", "risk_level": "none", "source": "keyword_wellbeing"}

    # 4. Ambiguous message -> call LLM classifier with last 2 turns of session context
    context_str = _format_recent_turns(recent_history, max_messages=4)
    classifier_input = (
        f"<conversation_context>\n{context_str}\n</conversation_context>\n\n"
        f"<user_message_data>\n{msg}\n</user_message_data>\n\n"
        "Classify <user_message_data> into JSON {\"label\": \"wellbeing\" | \"crisis\" | \"off_topic\"}."
    )

    try:
        raw_resp = call_gemini(
            DOMAIN_GUARD_PROMPT,
            classifier_input,
            temperature=0.0,
            json_mode=True,
            max_tokens=40,
            agent_name="domain_guard",
            user_id=user_id,
        )
        if not raw_resp or raw_resp.startswith("Error"):
            raise ValueError("LLM unavailable")

        cleaned = raw_resp.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)

        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Non-object JSON")

        label = str(parsed.get("label", "")).strip().lower()
        if label not in ("wellbeing", "crisis", "off_topic"):
            raise ValueError("Invalid classification label")

        return {
            "label": label,
            "risk_level": "elevated" if label == "crisis" else "none",
            "source": "llm_classifier",
        }
    except Exception:
        # Fail open to wellbeing (crisis keyword check already ran above)
        return {"label": "wellbeing", "risk_level": "none", "source": "fail_open_wellbeing"}


def check_domain(
    user_message: str,
    recent_history: Optional[List[Dict[str, str]]] = None,
    user_id: Optional[int] = None,
) -> Tuple[bool, str]:
    """
    Compatibility wrapper returning (is_allowed, response_text).
    """
    result = classify_domain(user_message, recent_history=recent_history, user_id=user_id)
    if result["label"] == "off_topic":
        return False, BLOCK_RESPONSE
    return True, ""
