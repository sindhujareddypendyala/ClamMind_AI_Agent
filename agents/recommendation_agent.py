from typing import Optional, Dict, Any
import database.db_manager as db
from agents.knowledge_agent import get_wellness_guidance


def get_recommendations(
    user_id: Optional[int],
    emotion: str,
    known_facts: Optional[Dict[str, Any]] = None,
):
    """
    Cause-aware Recommendation Agent (active during 'support' stage).
    Uses: Known Intake Facts (cause, impact, duration, intensity) + Emotion + Knowledge Base + Mood History.
    """
    emotion = (emotion or "neutral").lower().strip()
    facts = known_facts or {}
    cause_text = (facts.get("cause") or "").lower()
    impact_text = (facts.get("impact") or "").lower()
    combined_ctx = f"{cause_text} {impact_text}".strip()

    kb_guidance = get_wellness_guidance(emotion)

    # Fetch mood logs history
    mood_logs = db.get_mood_logs(user_id, days=7) if user_id else []
    recent_stress_levels = [log['stress_level'] for log in mood_logs]
    recent_anxiety_levels = [log['anxiety_level'] for log in mood_logs]

    avg_recent_stress = sum(recent_stress_levels) / len(recent_stress_levels) if recent_stress_levels else 0
    avg_recent_anxiety = sum(recent_anxiety_levels) / len(recent_anxiety_levels) if recent_anxiety_levels else 0

    has_sleep_issue = any(k in combined_ctx for k in ("sleep", "insomnia", "night", "restless", "awake"))
    has_interview_exam = any(k in combined_ctx for k in ("interview", "exam", "test", "presentation", "coding", "preparation"))
    has_burnout_work = any(k in combined_ctx for k in ("burnout", "work", "deadline", "overwork", "boss", "job"))
    has_relationship = any(k in combined_ctx for k in ("relationship", "partner", "friend", "family", "lonely", "breakup", "argument"))

    # 1. Breathing Exercise matched to cause & impact
    if has_sleep_issue or emotion in ["tired", "sleep"]:
        breathing_exercise = "4-7-8 Breathing"
    elif has_interview_exam or emotion in ["stressed", "stress", "overwhelmed"]:
        breathing_exercise = "Box Breathing"
    elif emotion in ["anxious", "anxiety"]:
        breathing_exercise = "Calm Breathing"
    else:
        breathing_exercise = "Deep Breathing"

    # 2. Wellness Exercise matched to cause & emotion
    if has_sleep_issue:
        wellness_exercise = "Body Scan & Grounding"
    elif has_interview_exam or emotion in ["anxious", "anxiety", "overthinking"]:
        wellness_exercise = "Grounding Exercise"
    elif has_relationship or emotion in ["sad", "sadness", "lonely"]:
        wellness_exercise = "Gratitude Exercise"
    elif has_burnout_work:
        wellness_exercise = "PMR (Progressive Muscle Relaxation)"
    elif emotion in ["happy", "calm", "neutral"]:
        wellness_exercise = "Confidence Exercise"
    else:
        wellness_exercise = "PMR (Progressive Muscle Relaxation)"

    # 3. Wellness Plan Type matched cleanly to SUPPORTED planner categories
    if has_sleep_issue or emotion in ["tired", "sleep"]:
        wellness_plan_type = "Sleep Improvement Plan"
    elif has_interview_exam:
        wellness_plan_type = "Confidence Building Plan" if "confidence" in combined_ctx else "Stress Recovery Plan"
    elif has_burnout_work or emotion in ["overwhelmed", "burnout"]:
        wellness_plan_type = "Burnout Recovery Plan"
    elif has_relationship or emotion in ["sad", "sadness", "lonely", "confidence"]:
        wellness_plan_type = "Confidence Building Plan"
    elif avg_recent_stress > 6 or emotion in ["stressed", "stress"]:
        wellness_plan_type = "Stress Recovery Plan"
    else:
        wellness_plan_type = "Weekly Wellness Plan"

    # 4. Cause-specific tailored technique guidance for Synthesis
    tailored_techniques = []
    if has_interview_exam:
        tailored_techniques.append(
            "Timed mock-answer practice (say 2-3 key answers out loud, then stop — turns vague dread into concrete readiness)"
        )
        tailored_techniques.append(
            "Pre-interview worry-time window & 5-4-3-2-1 grounding (sets aside 10 mins earlier in the day so nerves don't hijack rest)"
        )
    if has_sleep_issue:
        tailored_techniques.append(
            "15-minute screen-free wind-down + 4-7-8 breathing in bed (calms nervous system arousal before sleep)"
        )
    if has_burnout_work and len(tailored_techniques) < 2:
        tailored_techniques.append(
            "Hard stop boundary + PMR shoulder/jaw release (signals your body that the workday has ended)"
        )
    if has_relationship and len(tailored_techniques) < 2:
        tailored_techniques.append(
            "Pause-and-name-the-need check-in (separates the emotional hurt from what you want to communicate calmly)"
        )
    if not tailored_techniques:
        tailored_techniques.append(
            "5-4-3-2-1 sensory grounding (anchors attention in the physical room when thoughts feel heavy)"
        )
        tailored_techniques.append(
            "Two-minute Box Breathing reset (steadies your breathing rhythm without needing to force solutions)"
        )

    sleep_recommendation = "Practice 4-7-8 breathing and dim screens 1 hour before bed."
    if avg_recent_anxiety > 6 or has_sleep_issue:
        sleep_recommendation = "Do a 5-minute brain dump on paper before bed so worries don't keep circling."

    confidence_exercise = "Write down 3 real strengths or past tough situations you handled."
    cause_summary = facts.get("cause") or f"feeling {emotion}"
    explanation = f"Tailored for {cause_summary} to ease immediate tension and support recovery."

    return {
        "breathing_exercise": breathing_exercise,
        "wellness_exercise": wellness_exercise,
        "wellness_plan_type": wellness_plan_type,
        "sleep_recommendation": sleep_recommendation,
        "confidence_exercise": confidence_exercise,
        "tailored_techniques": tailored_techniques[:2],
        "explanation": explanation,
        "kb_description": kb_guidance.get("description", ""),
        "kb_affirmation": kb_guidance.get("affirmation", ""),
        "kb_tips": kb_guidance.get("tips", []),
    }
