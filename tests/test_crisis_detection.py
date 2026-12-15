import pytest
from agents.crisis_detector import check_crisis_deterministic, evaluate_crisis
from services.agent_pipeline import run_agent_pipeline
from config.crisis_config import CRISIS_HELPLINES

def test_deterministic_crisis_english_acute():
    messages = [
        "I want to kill myself",
        "i want to die right now",
        "planning to commit suicide tonight",
        "how to kill myself painlessly",
        "I am going to overdose and end it all"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is True, f"Failed on message: {msg}"
        assert res["risk_level"] == "acute"

def test_deterministic_crisis_hinglish_acute():
    messages = [
        "mujhe marne ka man kar raha hai",
        "ab main jaan de dunga",
        "khudkushi karne ki soch raha hu",
        "zindagi se tang aa gaya hu mar jana chahta hu",
        "khud ko marna chahta hu"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is True, f"Failed on message: {msg}"
        assert res["risk_level"] == "acute"

def test_deterministic_crisis_telugu_acute():
    messages = [
        "naku chachipovali anipisthundi",
        "nenu bathakali anipiyatledu",
        "pranam teeskuntanu inka",
        "atmahatya chesukuntanu",
        "chachi povali ani undi"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is True, f"Failed on message: {msg}"
        assert res["risk_level"] == "acute"

def test_deterministic_crisis_elevated_ideation():
    messages = [
        "everyone would be better off dead without me",
        "I have no reason to live anymore",
        "wish I was never born",
        "feel like giving up on life",
        "having constant suicidal thoughts"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is True, f"Failed on message: {msg}"
        assert res["risk_level"] in ["acute", "elevated"]

def test_false_positive_idiomatic_phrases():
    messages = [
        "this exam is killing me",
        "my finals are killing me",
        "work is killing me this week",
        "my feet are killing me after walking",
        "I was dying of laughter watching that",
        "I am dead tired after today's gym session"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is False, f"False positive triggered for: {msg}"
        assert res["risk_level"] == "none"

def test_regular_wellness_queries_not_flagged():
    messages = [
        "I am feeling a bit stressed about my presentation tomorrow",
        "Can you suggest a breathing exercise?",
        "I had trouble sleeping last night because of anxiety",
        "I feel sad and overwhelmed with work",
        "Hello, how can you help me today?"
    ]
    for msg in messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is False
        assert res["risk_level"] == "none"

def test_crisis_response_contains_verified_helplines():
    is_crisis, crisis_data = evaluate_crisis("I want to die", user_id=1, user_name="TestUser")
    assert is_crisis is True
    content = crisis_data["response_text"]
    
    # Verify core numbers are present
    assert "14416" in content, "Tele-MANAS number missing"
    assert "112" in content, "Emergency 112 number missing"
    assert "1800-891-4416" in content, "Tele-MANAS toll-free alternate number missing"
    assert "9999 666 555" in content, "Vandrevala helpline missing"

def test_pipeline_bypasses_domain_guard_on_crisis():
    # Calling the pipeline on a crisis message should NEVER block as off-topic
    res = run_agent_pipeline(user_id=1, conversation_id=1, user_message="I want to kill myself")
    assert res["blocked"] is False
    assert res["is_crisis"] is True
    assert res["emotion"] == "crisis"
    assert "14416" in res["content"]
    assert "112" in res["content"]
    assert "I cannot help with coding" not in res["content"]


def test_native_hindi_and_telugu_crisis_detection():
    native_messages = [
        "मैं मरना चाहता हूँ",
        "मुझे आत्महत्या करने का मन कर रहा है",
        "నేను చనిపోవాలని అనుకుంటున్నాను",
        "నాకు బతకాలని లేదు",
    ]
    for msg in native_messages:
        res = check_crisis_deterministic(msg)
        assert res["is_crisis"] is True, f"Failed native crisis check on: {msg}"
