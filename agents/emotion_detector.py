from services.gemini_service import call_gemini
from prompts.templates import EMOTION_DETECTOR_PROMPT

def detect_emotion(user_message):
    """
    Analyzes user message and returns the detected emotion as a string.
    Uses high-precision keyword detection first, then LLM.
    """
    msg_lower = user_message.lower()
    
    # Priority keyword detection
    if any(k in msg_lower for k in ["stress", "stressed", "stressful", "pressured", "pressure"]):
        return "stressed"
    if any(k in msg_lower for k in ["anxious", "anxiety", "panic", "overthink", "overthinking", "nervous", "worry", "worried"]):
        return "anxious"
    if any(k in msg_lower for k in ["sad", "depressed", "down", "crying", "heartbroken", "hopeless", "unhappy"]):
        return "sad"
    if any(k in msg_lower for k in ["tired", "exhausted", "drained", "fatigue", "insomnia", "burnout", "sleep"]):
        return "tired"
    if any(k in msg_lower for k in ["overwhelmed", "too much", "swamped", "overloaded"]):
        return "overwhelmed"
    if any(k in msg_lower for k in ["lonely", "alone", "isolated", "nobody"]):
        return "lonely"
    if any(k in msg_lower for k in ["angry", "frustrated", "annoyed", "mad", "furious"]):
        return "angry"
    if any(k in msg_lower for k in ["happy", "great", "good", "excited", "joy"]):
        return "happy"
    if any(k in msg_lower for k in ["calm", "relaxed", "peaceful"]):
        return "calm"

    try:
        response = call_gemini(EMOTION_DETECTOR_PROMPT, f"User Message: {user_message}", temperature=0.1, max_tokens=10)
        if response and not response.startswith("Error"):
            emotion = response.strip().lower()
            valid_emotions = ["anxious", "stressed", "sad", "angry", "tired", "overwhelmed", "lonely", "happy", "calm", "neutral"]
            for e in valid_emotions:
                if e in emotion:
                    return e
    except Exception as e:
        print(f"Emotion detection error: {e}")
        
    return "neutral"
