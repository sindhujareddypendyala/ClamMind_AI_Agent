import json
from typing import Optional, Dict, Any, List
from services.gemini_service import call_gemini
from prompts.templates import THERAPIST_PROMPT


def generate_therapeutic_guidance(
    user_message: str,
    emotion: str,
    memory_context: str = "",
    user_id: Optional[int] = None,
    stage: str = "support",
    known_facts: Optional[Dict[str, Any]] = None,
    missing_facts: Optional[List[str]] = None,
    next_question: Optional[str] = None,
) -> str:
    """
    Generates stage-aware CBT-based strategy grounded strictly in verified known_facts and memory context.
    """
    facts = known_facts or {}
    missing = missing_facts if missing_facts is not None else []
    user_prompt = f"""Active Intake Stage: {stage}
Known Facts (JSON): {json.dumps(facts)}
Missing Facts: {json.dumps(missing)}
Suggested Follow-Up Question: {next_question or "None"}
Detected Emotion: {emotion}

<user_input>
{user_message}
</user_input>

User Memory Context:
{memory_context}

Generate concise stage-compliant therapeutic strategy. Do NOT invent any cause absent from Known Facts, do NOT recommend techniques during listen/explore stages, and NEVER diagnose or advise on medication.
"""
    try:
        guidance = call_gemini(
            THERAPIST_PROMPT,
            user_prompt,
            temperature=0.5,
            max_tokens=220,
            agent_name="therapist",
            user_id=user_id,
        )
        if guidance and not guidance.startswith("Error"):
            return guidance
    except Exception:
        pass

    if stage == "listen":
        return "Offer one short validating sentence acknowledging the emotion, then ask one open question about what is behind it. Give no exercises or advice."
    if stage == "explore":
        cause = facts.get("cause") or "what they shared"
        return f"Mirror '{cause}' in the user's own words and ask one focused follow-up question about duration, intensity, or impact. Give no list of techniques."
    return "Reflect the user's specific known_facts warmly and suggest 1-2 cause-specific coping steps with a brief reason each. Do not invent causes, diagnose, or prescribe."
