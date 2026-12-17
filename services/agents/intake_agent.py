import json
import re
from typing import Optional, List, Dict, Any

import database.db_manager as db
from prompts.templates import INTAKE_PROMPT
from services.gemini_service import call_gemini
from utils.logging_config import log_intake_event

FACT_KEYS = ("cause", "duration", "intensity", "impact", "tried")
SECONDARY_KEYS = ("duration", "intensity", "impact", "tried")
VALID_STAGES = ("listen", "explore", "support")

GREETING_WORDS = {
    "hi", "hello", "hey", "good morning", "good afternoon", "good evening",
    "thanks", "thank you", "thx", "ok", "okay", "bye", "goodbye",
}
NEGATIVE_HINT_WORDS = (
    "stress", "stressed", "anxious", "anxiety", "sad", "low", "down", "depressed",
    "overwhelm", "overwhelmed", "tired", "exhaust", "burnout", "panic", "lonely",
    "angry", "frustrat", "upset", "cry", "worry", "worried", "scared", "nervous",
    "can't sleep", "insomnia", "sleep", "struggling", "hurt", "empty", "hopeless",
)
UNKNOWN_PATTERNS = (
    "don't know", "dont know", "do not know", "not sure", "no idea",
    "idk", "nothing specific", "can't say", "cant say", "hard to explain",
    "just feel", "no reason", "nothing particular",
)


def _clean_str(val: Any, max_len: int = 240) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("null", "none", "n/a", "unknown", "nil", "unspecified"):
        return None
    return s[:max_len]


def _clean_intensity(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        num = int(round(val))
        return num if 1 <= num <= 10 else None
    s = str(val).strip()
    match = re.search(r"\b(10|[1-9])\b", s)
    if match:
        num = int(match.group(1))
        return num if 1 <= num <= 10 else None
    return None


def _format_recent_turns(recent_history: Optional[List[Dict[str, str]]], max_messages: int = 12) -> str:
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


def compute_missing_facts(facts: Dict[str, Any]) -> List[str]:
    return [k for k in FACT_KEYS if facts.get(k) is None]


def is_mild_or_greeting(user_message: str, emotion: str) -> bool:
    """Returns True for greetings, pleasantries, or clearly positive check-ins with no distress."""
    msg = (user_message or "").strip().lower()
    cleaned = re.sub(r"[^\w\s']", "", msg).strip()
    lower_emo = (emotion or "neutral").lower().strip()

    has_negative_hint = any(w in msg for w in NEGATIVE_HINT_WORDS)
    if has_negative_hint:
        return False

    if cleaned in GREETING_WORDS or any(cleaned.startswith(g + " ") for g in ("hi", "hello", "hey", "thank")):
        if len(cleaned.split()) <= 6:
            return True

    if lower_emo in ("happy", "calm", "positive"):
        return True

    return False


def _is_unknown_or_vague(user_message: str) -> bool:
    msg = (user_message or "").strip().lower()
    return any(p in msg for p in UNKNOWN_PATTERNS)


def resolve_intake_stage(
    emotion: str,
    user_message: str,
    intake_result: Dict[str, Any],
) -> str:
    """
    Deterministically enforces calm stage progression:
    - Mild/positive/greeting without active negative intake -> 'natural' (skip intake)
    - Parsing failure -> 'explore' (unless question budget >= 3 -> 'support')
    - Negative emotion & cause is null -> 'listen' (until 2 unknown/idk turns or 3 questions -> 'support')
    - Cause known & 0 secondary facts & <3 questions -> 'explore'
    - Cause + >=1 secondary fact OR budget exhausted -> 'support'
    """
    facts = intake_result.get("known_facts") or {}
    prev_q = int(intake_result.get("prev_questions_asked", 0))
    parse_failed = bool(intake_result.get("parse_failed", False))
    has_cause = facts.get("cause") is not None
    secondary_count = sum(1 for k in SECONDARY_KEYS if facts.get(k) is not None)
    unknown_reason = _is_unknown_or_vague(user_message)

    if not has_cause and prev_q == 0 and is_mild_or_greeting(user_message, emotion):
        return "natural"

    if not has_cause and unknown_reason and prev_q >= 2:
        return "support"

    if parse_failed:
        return "support" if prev_q >= 3 else "explore"

    if not has_cause:
        if unknown_reason and prev_q >= 2:
            return "support"
        if prev_q >= 3:
            return "support"
        if (emotion or "neutral").lower() in ("happy", "calm", "positive") and not any(
            w in (user_message or "").lower() for w in NEGATIVE_HINT_WORDS
        ):
            return "natural"
        return "listen"

    # Cause is known
    if secondary_count >= 1:
        return "support"
    if prev_q >= 3:
        return "support"
    if unknown_reason and prev_q >= 2:
        return "support"
    return "explore"


def run_intake(
    user_message: str,
    recent_history: Optional[List[Dict[str, str]]] = None,
    conversation_id: Optional[int] = None,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Extracts structured wellness intake facts from the last ~6 turns using a single
    delimited LLM JSON call. Preserves already-known facts (never overwrites with null)
    and logs metadata only.
    """
    prev_state = db.get_intake_state(conversation_id) if conversation_id else {
        "cause": None,
        "duration": None,
        "intensity": None,
        "impact": None,
        "tried": None,
        "stage": "listen",
        "questions_asked": 0,
    }
    prev_facts = {k: prev_state.get(k) for k in FACT_KEYS}
    prev_questions = int(prev_state.get("questions_asked", 0))

    if prev_questions == 0 and prev_facts.get("cause") is None and is_mild_or_greeting(user_message, "neutral"):
        log_intake_event(user_id=user_id, stage="natural", filled_fields=[], parse_ok=True)
        return {
            "known_facts": dict(prev_facts),
            "missing_facts": compute_missing_facts(prev_facts),
            "stage": "natural",
            "next_question": None,
            "prev_questions_asked": prev_questions,
            "parse_failed": False,
        }

    history_str = _format_recent_turns(recent_history, max_messages=12)
    user_prompt = (
        f"<known_facts>\n{json.dumps(prev_facts)}\n</known_facts>\n\n"
        f"<questions_asked_so_far>{prev_questions}</questions_asked_so_far>\n\n"
        f"<conversation_context>\n{history_str}\n</conversation_context>\n\n"
        f"<user_message_data>\n{(user_message or '').strip()}\n</user_message_data>\n\n"
        "Extract or update facts strictly from user statements inside <user_message_data> and <conversation_context>. "
        "Respond strictly with JSON."
    )

    try:
        raw = call_gemini(
            INTAKE_PROMPT,
            user_prompt,
            temperature=0.1,
            json_mode=True,
            max_tokens=512,
            agent_name="intake",
            user_id=user_id,
        )
        if not raw or raw.startswith("Error"):
            raise ValueError("Intake LLM unavailable")

        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)

        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Intake output must be a JSON object")

        extracted = {
            "cause": _clean_str(parsed.get("cause"), 240),
            "duration": _clean_str(parsed.get("duration"), 115),
            "intensity": _clean_intensity(parsed.get("intensity")),
            "impact": _clean_str(parsed.get("impact"), 240),
            "tried": _clean_str(parsed.get("tried"), 240),
        }

        # Never overwrite an already known non-null fact with null
        merged = {}
        for k in FACT_KEYS:
            merged[k] = prev_facts[k] if prev_facts.get(k) is not None else extracted.get(k)

        llm_stage = str(parsed.get("stage", "")).strip().lower()
        if llm_stage not in VALID_STAGES:
            llm_stage = "explore"

        next_question = _clean_str(parsed.get("next_question"), 220)
        filled_fields = [k for k in FACT_KEYS if merged.get(k) is not None]
        log_intake_event(user_id=user_id, stage=llm_stage, filled_fields=filled_fields, parse_ok=True)

        return {
            "known_facts": merged,
            "missing_facts": compute_missing_facts(merged),
            "stage": llm_stage,
            "next_question": next_question,
            "prev_questions_asked": prev_questions,
            "parse_failed": False,
        }
    except Exception:
        filled_fields = [k for k in FACT_KEYS if prev_facts.get(k) is not None]
        log_intake_event(user_id=user_id, stage="explore", filled_fields=filled_fields, parse_ok=False)
        return {
            "known_facts": dict(prev_facts),
            "missing_facts": compute_missing_facts(prev_facts),
            "stage": "explore",
            "next_question": None,
            "prev_questions_asked": prev_questions,
            "parse_failed": True,
        }
