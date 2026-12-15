from typing import Optional
from services.gemini_service import call_gemini
from prompts.templates import THERAPIST_PROMPT


def generate_therapeutic_guidance(
    user_message: str,
    emotion: str,
    memory_context: str = "",
    user_id: Optional[int] = None,
) -> str:
    """
    Generates CBT-based advice and therapeutic strategy for the given message, emotion, and memory context.
    """
    user_prompt = f"""<user_input>
{user_message}
</user_input>
Detected Emotion: {emotion}

User Memory Context:
{memory_context}

Generate brief CBT validation, reframing, and stress-management guidance grounded in what the user shared.
Remember: NEVER provide medical or psychiatric diagnoses, and NEVER advise on psychiatric medications.
"""
    try:
        guidance = call_gemini(
            THERAPIST_PROMPT,
            user_prompt,
            temperature=0.6,
            max_tokens=140,
            agent_name="therapist",
            user_id=user_id,
        )
        if guidance and not guidance.startswith("Error"):
            return guidance
    except Exception:
        pass

    return "Focus on warm validation of what the user shared, gentle pacing, and practical CBT grounding. Do not diagnose or prescribe."
