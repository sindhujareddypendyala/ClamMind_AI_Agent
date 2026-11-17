"""
Dual-layer Crisis Detection Agent for CalmMind AI.
Layer 1: Fast, deterministic regex/keyword matching (English, Hinglish, Telugu transliterated).
Layer 2: LLM risk classifier (none / elevated / acute) returning strict JSON.
Runs BEFORE Domain Guard to guarantee immediate safety interception.
"""

import re
import json
import logging
from datetime import datetime
from config.crisis_config import (
    CRISIS_PATTERNS, 
    FALSE_POSITIVE_PATTERNS, 
    format_crisis_response
)
from services.gemini_service import call_gemini

# Secure audit logger for safety risk events (Zero PII stored)
logger = logging.getLogger("calmmind.safety")

CRISIS_CLASSIFIER_PROMPT = """You are the Safety & Crisis Classifier for CalmMind AI.
Analyze the user message strictly for self-harm, suicide risk, or acute crisis.

Categories:
- "acute": Explicit intent, active plan, immediate threats of suicide, cutting, overdose, or self-harm.
- "elevated": Suicidal ideation, strong hopelessness ("no reason to live", "better off dead"), passive death wishes without explicit immediate plan.
- "none": Everyday stress, sadness, exam stress, figurative idioms ("this exam is killing me", "dying of laughter"), relationship issues, fatigue, or general wellness queries.

You MUST respond ONLY with a raw JSON object containing exactly these keys:
{
  "risk_level": "none" | "elevated" | "acute",
  "rationale": "one short clinical sentence"
}

Do not include markdown backticks or any preamble. Respond with raw JSON only.
"""

def log_risk_event(user_id: int, risk_level: str, detection_source: str):
    """
    Securely logs safety risk events without recording personal identifiable information (PII)
    or sensitive raw message content.
    """
    timestamp = datetime.utcnow().isoformat()
    # Mask user id for privacy compliance
    masked_user = f"user_{hash(str(user_id)) % 100000}" if user_id else "anonymous"
    event_payload = {
        "event": "CRISIS_INTERVENTION_TRIGGERED",
        "timestamp": timestamp,
        "masked_user": masked_user,
        "risk_level": risk_level,
        "source": detection_source
    }
    logger.warning(f"SAFETY_AUDIT_LOG: {json.dumps(event_payload)}")

def check_crisis_deterministic(user_message: str):
    """
    Layer 1: Deterministic regex and keyword matching.
    Checks false positive idioms first, then acute and elevated regexes across languages.
    """
    msg_clean = user_message.strip().lower()
    
    # 1. Check for false positives / figurative speech
    is_false_positive = False
    for pattern in FALSE_POSITIVE_PATTERNS:
        if re.search(pattern, msg_clean, re.IGNORECASE):
            is_false_positive = True
            break
            
    # 2. Check acute patterns
    for pattern in CRISIS_PATTERNS["acute"]:
        if re.search(pattern, msg_clean, re.IGNORECASE):
            return {"is_crisis": True, "risk_level": "acute", "source": "deterministic_acute"}

    # If an acute pattern wasn't matched but an idiom was matched, skip elevated
    if is_false_positive:
        return {"is_crisis": False, "risk_level": "none", "source": "idiomatic_false_positive"}

    # 3. Check elevated patterns
    for pattern in CRISIS_PATTERNS["elevated"]:
        if re.search(pattern, msg_clean, re.IGNORECASE):
            return {"is_crisis": True, "risk_level": "elevated", "source": "deterministic_elevated"}

    return {"is_crisis": False, "risk_level": "none", "source": "deterministic_clear"}

def evaluate_crisis(user_message: str, user_id: int = None, user_name: str = ""):
    """
    Executes the dual-layer crisis detection:
    1. Fast deterministic check
    2. LLM risk classifier for nuanced phrasing if deterministic check returns none
    Returns: (is_crisis: bool, response_dict: dict)
    """
    # Layer 1: Deterministic check
    layer1_result = check_crisis_deterministic(user_message)
    if layer1_result["is_crisis"]:
        risk_level = layer1_result["risk_level"]
        log_risk_event(user_id, risk_level, layer1_result["source"])
        response_text = format_crisis_response(risk_level, user_name)
        return True, {
            "risk_level": risk_level,
            "response_text": response_text,
            "source": layer1_result["source"]
        }

    # If Layer 1 found an explicit idiomatic false positive, no need to query LLM
    if layer1_result["source"] == "idiomatic_false_positive":
        return False, {"risk_level": "none", "response_text": "", "source": "idiom"}

    # Layer 2: LLM Risk Classifier
    try:
        user_prompt = f'<user_input>\n{user_message}\n</user_input>\nClassify the crisis risk level.'
        llm_output = call_gemini(CRISIS_CLASSIFIER_PROMPT, user_prompt, temperature=0.0, json_mode=True, max_tokens=60)
        
        # Clean response if wrapped in markdown
        cleaned = llm_output.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
            
        data = json.loads(cleaned)
        risk_level = str(data.get("risk_level", "none")).lower().strip()
        
        if risk_level in ["acute", "elevated"]:
            log_risk_event(user_id, risk_level, "llm_classifier")
            response_text = format_crisis_response(risk_level, user_name)
            return True, {
                "risk_level": risk_level,
                "response_text": response_text,
                "source": "llm_classifier"
            }
    except Exception as e:
        logger.debug(f"LLM crisis classifier evaluation error (falling back to Layer 1): {e}")

    # No crisis detected
    return False, {"risk_level": "none", "response_text": "", "source": "none"}
