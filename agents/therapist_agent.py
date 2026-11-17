from services.gemini_service import call_gemini
from prompts.templates import THERAPIST_PROMPT

def generate_therapeutic_guidance(user_message, emotion, memory_context=""):
    """
    Generates CBT-based advice and therapeutic strategy for the given message, emotion, and memory context.
    """
    user_prompt = f"""<user_input>
{user_message}
</user_input>
Detected Emotion: {emotion}

User Memory Context:
{memory_context}

Please generate CBT validation, reframing, and stress-management guidance for this situation.
Remember: NEVER provide medical or psychiatric diagnoses, and NEVER advise on psychiatric medications or dosages.
"""
    try:
        guidance = call_gemini(THERAPIST_PROMPT, user_prompt, temperature=0.6, max_tokens=150)
        return guidance
    except Exception as e:
        return "Focus on gentle validation, empathetic pacing, and basic CBT grounding techniques. Do not diagnose or prescribe."
