import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
import database.db_manager as db

@pytest.fixture
def client():
    db.init_db()
    return TestClient(app)

@pytest.fixture
def test_user(client):
    import uuid
    email = f"kavya_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Kavya",
            "age": 24,
            "occupation": "Software Developer",
            "email": email,
            "password": "Password123",
        },
    )
    assert res.status_code == 200
    data = res.json()
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "user": data["user"],
    }

def test_memory_recall_across_turns(client, test_user):
    """Verify that multiple messages in a conversation accumulate and recall memory."""
    headers = test_user["headers"]
    
    # 1. Create a conversation
    conv_res = client.post("/api/chat/conversations", json={"title": "Career Stress Discussion"}, headers=headers)
    assert conv_res.status_code == 200
    conv_id = conv_res.json()["conversation"]["id"]

    mock_synthesis_reply = (
        "I hear how much pressure you are facing with your team project, Kavya. "
        "Carrying all the workload alone is exhausting. Would you like to try 4-7-8 breathing together?"
    )

    with patch("services.agent_pipeline.call_gemini", return_value=mock_synthesis_reply):
        # First turn: user mentions project deadline
        turn1 = client.post("/api/chat/message", json={
            "conversation_id": conv_id,
            "message": "My team project deadline is tomorrow and my teammates are not responding."
        }, headers=headers)
        assert turn1.status_code == 200
        assert "content" in turn1.json()["response"]

        # Check messages stored in database
        history = client.get(f"/api/chat/messages?conversation_id={conv_id}", headers=headers).json()
        assert len(history) == 2  # user + assistant

        # Second turn: verify memory manager retrieves previous messages
        from agents.memory_manager import get_context_memory
        mem = get_context_memory(test_user["user"]["id"], conv_id)
        assert "team project deadline" in mem.lower() or "kavya" in mem.lower()

def test_mood_aggregation_after_conversation(client, test_user):
    """Verify that conversation auto-logs mood and affects analytics."""
    headers = test_user["headers"]
    uid = test_user["user"]["id"]

    # Create conversation and send an anxious message
    conv_res = client.post("/api/chat/conversations", json={"title": "Check-in"}, headers=headers)
    conv_id = conv_res.json()["conversation"]["id"]

    with patch("services.agent_pipeline.call_gemini", return_value="Take a deep breath with me."):
        client.post("/api/chat/message", json={
            "conversation_id": conv_id,
            "message": "I feel anxious and worried about my exam tomorrow."
        }, headers=headers)

    # Check mood logs endpoint
    mood_res = client.get("/api/mood/logs", headers=headers)
    assert mood_res.status_code == 200
    analytics = mood_res.json()["analytics"]
    assert "wellness_score" in analytics
    assert "daily_trends" in analytics
    assert "weekly_trends" in analytics

def test_personalized_plan_generation_with_mocked_llm(client, test_user):
    """Verify personalized wellness plan creation endpoint."""
    headers = test_user["headers"]

    mock_llm_plan = """{
        "title": "Exam Calm & Focus Plan",
        "description": "A tailored plan to ground your mind and ease study anxiety.",
        "tasks": [
            {"task": "Morning: 5-minute box breathing before studying", "done": false},
            {"task": "Afternoon: 10-minute mindful outdoor walk", "done": false},
            {"task": "Evening: 15-minute screen-free wind down", "done": false},
            {"task": "Weekly Goal: Maintain consistent 7+ hours sleep", "done": false}
        ]
    }"""

    with patch("services.gemini_service.call_gemini", return_value=mock_llm_plan):
        res = client.post("/api/plans/generate_personalized", json={
            "goal": "Reduce Exam Stress",
            "stress_level": 7,
            "sleep_quality": 5,
            "available_time": "15 minutes",
            "activities": ["walking", "breathing"],
            "challenge": "Racing thoughts before bed"
        }, headers=headers)

        assert res.status_code == 200
        assert res.json()["status"] == "success"
        plan_id = res.json()["plan_id"]
        assert plan_id is not None

        # Verify plan in get_plans
        plans = client.get("/api/plans", headers=headers).json()
        assert any(p["id"] == plan_id for p in plans)
