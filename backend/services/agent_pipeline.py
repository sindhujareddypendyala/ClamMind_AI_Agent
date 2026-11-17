from agents.crisis_detector import evaluate_crisis
from agents.domain_guard import check_domain
from agents.emotion_detector import detect_emotion
from agents.memory_manager import get_context_memory
from agents.therapist_agent import generate_therapeutic_guidance
from agents.mood_prediction_agent import get_mood_pipeline_context
from agents.knowledge_agent import get_wellness_guidance
from agents.recommendation_agent import get_recommendations
from agents.wellness_planner_agent import DESCRIPTIONS as PLAN_DESCRIPTIONS
from services.gemini_service import call_gemini
from prompts.templates import SYNTHESIS_PROMPT

def generate_personalized_fallback(user_id, user_message, emotion, recs):
    import database.db_manager as db
    
    user_name = ""
    try:
        user = db.get_user_by_id(user_id) if user_id and hasattr(db, 'get_user_by_id') else None
        if user and isinstance(user, dict):
            user_name = user.get('name', '').strip()
    except Exception:
        pass
        
    name_str = f", {user_name}" if user_name else ""
    msg_lower = user_message.lower()
    
    # 1. Direct request for exercises / recommendations / tips
    if any(k in msg_lower for k in ["exercise", "exercises", "recommend", "technique", "techniques", "tips", "reduce", "help with", "how to"]):
        return (
            f"Here are three practical techniques to help reduce feeling {emotion}{name_str}:\n\n"
            f"1. 🫁 **{recs['breathing_exercise']}**: Take 4 seconds to inhale deeply, hold for 4 seconds, and exhale slowly for 4 seconds. Repeat 4 cycles.\n"
            f"2. 🌿 **{recs['wellness_exercise']}**: Take a 5-minute sensory pause. Identify 3 things you can see around you right now and 2 things you can touch.\n"
            f"3. 📋 **{recs['wellness_plan_type']}**: Focus on just one small task for the next 10 minutes without worrying about the rest of your day.\n\n"
            f"Would you like to try the {recs['breathing_exercise']} together right now?"
        )
        
    # 2. Stressed / pressure
    if emotion == "stressed":
        return (
            f"I hear you{name_str}. Feeling stressed and carrying so much pressure can be really heavy, "
            f"and it's completely okay to take a pause right now. "
            f"Let's slow things down together. Try taking a deep breath and focusing only on the next immediate step. "
            f"If you'd like, we can try a gentle {recs['breathing_exercise']} breathing exercise together. "
            f"What's been weighing on your mind the most today?"
        )
        
    # 3. Anxious / overthinking / panic
    if emotion in ["anxious", "overwhelmed"]:
        return (
            f"I completely understand{name_str}. When overthinking or anxiety takes over, thoughts can feel like they're racing out of control. "
            f"Let's anchor yourself right here. Try placing your feet flat on the floor and taking one slow, deep breath. "
            f"We can also guide you through a calming {recs['breathing_exercise']} exercise to quiet your mind. "
            f"What specific thought is looping in your mind right now?"
        )
        
    # 4. Sad / lonely
    if emotion in ["sad", "lonely"]:
        return (
            f"I'm really sorry you're feeling this way{name_str}. Feeling down or isolated can make everything feel heavy, "
            f"but please know that your feelings are valid and you don't have to carry them all by yourself. "
            f"Take things gently today. Would you like to talk about what's making you feel this way, or try a comforting {recs['wellness_exercise']}?"
        )
        
    # 5. Tired / burnout
    if emotion == "tired":
        return (
            f"It sounds like you're feeling really drained{name_str}. When your body and mind are exhausted, even simple things take immense effort. "
            f"Give yourself full permission to rest without guilt today. "
            f"What is one small thing you can pause or set aside for now so you can catch your breath?"
        )
        
    # Default warm fallback
    return (
        f"I hear you{name_str}. Thank you for sharing how you're feeling today. "
        f"Whatever you're going through, taking it one moment at a time is enough. "
        f"If you'd like, we can try a gentle {recs['breathing_exercise']} breathing exercise together or explore a quick wellness activity. "
        f"How can I best support you right now?"
    )

def run_agent_pipeline(user_id, conversation_id, user_message):
    """
    Executes the upgraded Multi-Agent pipeline:
    1. Domain Guard Check
    2. Emotion Detection
    3. Memory assembly
    4. Therapist guidance generation
    5. Mood history context gathering
    6. Knowledge Base retrieval (Knowledge Base Agent)
    7. Recommendation selection (Emotion + Knowledge Base + Mood History)
    8. Gemini (Groq Llama 3.1) Synthesis
    
    Returns: A dictionary with 'content', 'emotion', 'exercises', 'plan', 'blocked', 'suggestions'.
    """
    # 0. Safety & Crisis Detection (Runs BEFORE Domain Guard to prevent any crisis blockage)
    user_name = ""
    if user_id:
        try:
            u = db.get_user_by_id(user_id)
            if u:
                user_name = u.get("name", "")
        except Exception:
            pass

    is_crisis, crisis_data = evaluate_crisis(user_message, user_id=user_id, user_name=user_name)
    if is_crisis:
        return {
            "content": crisis_data["response_text"],
            "emotion": "crisis",
            "exercises": {
                "breathing": "Calm Breathing",
                "wellness": "Grounding Exercise"
            },
            "plan": "Crisis Support",
            "blocked": False,
            "is_crisis": True,
            "risk_level": crisis_data.get("risk_level", "elevated"),
            "suggestions": ["Tele-MANAS (14416)", "Emergency (112)", "Breathing Exercise"]
        }

    # 1. Domain Guard Check
    is_allowed, block_response = check_domain(user_message)
    if not is_allowed:
        return {
            "content": block_response,
            "emotion": "neutral",
            "exercises": None,
            "plan": None,
            "blocked": True,
            "is_crisis": False,
            "suggestions": ["Mood Tracker"]
        }
    
    # 2. Emotion Detection
    emotion = detect_emotion(user_message)
    
    # 3. Memory Assembly
    memory_context = get_context_memory(user_id, conversation_id)
    
    # 4. Therapist Guidance (CBT Strategy)
    therapist_guidance = generate_therapeutic_guidance(user_message, emotion, memory_context)
    
    # 5. Mood History Context
    mood_context = get_mood_pipeline_context(user_id)
    
    # 6. Knowledge Base guidance
    kb_guidance = get_wellness_guidance(emotion)
    
    # 7. Recommendations
    recs = get_recommendations(user_id, emotion)
    
    # 8. Plan Context
    plan_title = recs['wellness_plan_type']
    plan_desc = PLAN_DESCRIPTIONS.get(plan_title, "Personalized wellness plan.")
    
    # Assemble synthesis prompt
    user_prompt = f"""
Current User Message: "{user_message}"
Detected Emotion: {emotion}

Memory Context:
{memory_context}

Recent Mood logs Context:
{mood_context}

Therapist Guidance Strategy:
{therapist_guidance}

Knowledge Base Guidelines:
- Description: {kb_guidance.get('description')}
- Affirmation: {kb_guidance.get('affirmation')}
- Tips: {", ".join(kb_guidance.get('tips', []))}

Recommendations:
- Breathing Exercise: {recs['breathing_exercise']}
- Wellness Exercise: {recs['wellness_exercise']}
- Recommended Plan: {recs['wellness_plan_type']} ({plan_desc})
- Sleep Recommendation: {recs['sleep_recommendation']}
- Confidence Exercise: {recs['confidence_exercise']}
- Rationale: {recs['explanation']}

Please synthesize these inputs and write the final response to the user. Strictly follow the word capping (80-120 words) and structure rules (Empathy, Guidance, Exercise, Follow-up Question).
"""
    
    try:
        final_response = call_gemini(SYNTHESIS_PROMPT, user_prompt, temperature=0.7, max_tokens=150)
        if not final_response or final_response.startswith("Error") or "Error communicating with Groq API" in final_response:
            raise ValueError(final_response)
    except Exception as e:
        print(f"Synthesis call fallback: {e}")
        final_response = generate_personalized_fallback(user_id, user_message, emotion, recs)

    # Dynamic suggestions for the frontend buttons
    suggestions = ["Breathing Exercise", "Recovery Plan", "Mood Tracker"]

    return {
        "content": final_response,
        "emotion": emotion,
        "exercises": {
            "breathing": recs['breathing_exercise'],
            "wellness": recs['wellness_exercise']
        },
        "plan": recs['wellness_plan_type'],
        "blocked": False,
        "is_crisis": False,
        "suggestions": suggestions
    }
