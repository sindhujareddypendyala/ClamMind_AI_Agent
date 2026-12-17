import json
import logging
import os
import uuid
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from main import app
from database.session import SessionLocal
from database.models import ConversationState

client = TestClient(app)


def _register_user(name="Ananya"):
    email = f"intake_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "age": 24,
            "occupation": "Software Engineer",
            "email": email,
            "password": "Password123",
        },
    )
    assert res.status_code == 200
    data = res.json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


def _scripted_intake_mock():
    """
    Scripted mock of services.gemini_service.requests.post driving realistic multi-turn
    intake extraction, therapist guidance, and synthesis replies.
    """
    def fake_post(url, headers=None, json=None, timeout=None):
        msgs = json["messages"]
        sys_msg = msgs[0]["content"] if msgs else ""
        raw_user = msgs[-1]["content"] if msgs else ""
        import re as _re
        m_data = _re.search(r"<user_message_data>\s*(.*?)\s*</user_message_data>", raw_user, _re.S)
        last_user = m_data.group(1) if m_data else raw_user
        lower_u = last_user.lower()
        resp = MagicMock()
        resp.status_code = 200

        if "Intake Agent" in sys_msg:
            if "interview preparation" in lower_u:
                payload = {
                    "cause": "interview preparation",
                    "duration": None,
                    "intensity": None,
                    "impact": None,
                    "tried": None,
                    "stage": "explore",
                    "next_question": "How long has this interview stress been building up, or how is it affecting your daily routine?",
                }
            elif "week" in lower_u and ("sleep" in lower_u or "8/10" in lower_u):
                payload = {
                    "cause": None,  # Intentionally null to test fact preservation!
                    "duration": "a week",
                    "intensity": 8,
                    "impact": "trouble sleeping",
                    "tried": None,
                    "stage": "support",
                    "next_question": None,
                }
            else:
                payload = {
                    "cause": None,
                    "duration": None,
                    "intensity": None,
                    "impact": None,
                    "tried": None,
                    "stage": "listen",
                    "next_question": "What has been weighing on you behind that feeling?",
                }
            import json as _json
            resp.json.return_value = {"choices": [{"message": {"content": _json.dumps(payload)}}]}
            return resp

        if "Therapist Agent" in sys_msg:
            resp.json.return_value = {
                "choices": [{"message": {"content": "Follow stage rules strictly using only known_facts."}}]
            }
            return resp

        if "STRICT RESPONSE RULES" in sys_msg:
            if "Active Stage: listen" in sys_msg:
                if "feel low" in lower_u or "don't know" in lower_u or "no idea" in lower_u:
                    content = "It sounds tiring to carry that low feeling without knowing why. Has anything felt heavier lately, or did it show up all of a sudden?"
                else:
                    content = "Feeling stressed and worn out takes a lot out of you. What has been weighing on your mind the most behind that stress?"
            elif "Active Stage: explore" in sys_msg:
                content = "Preparing for an interview can bring a lot of pressure. How long has your interview preparation been feeling this heavy, and is it affecting things like focus or rest?"
            elif "Active Stage: support" in sys_msg:
                if "interview preparation" in sys_msg:
                    content = (
                        "Carrying 8/10 interview preparation stress for a week while struggling to sleep sounds exhausting. "
                        "Two things that fit this: try a 15-minute timed mock-answer practice earlier in the day so prep feels bounded, "
                        "and a 10-minute screen-free sleep wind-down before bed to calm your nervous system. "
                        "Would you like to start with one of these tonight?"
                    )
                else:
                    content = (
                        "Even without a clear single trigger, carrying that heavy low mood takes real energy. "
                        "A gentle 5-4-3-2-1 sensory grounding or stepping outside for two slow minutes can ease mental fog without forcing answers. "
                        "Would trying one small reset right now help?"
                    )
            else:
                content = "I'm glad to hear from you today! How is your day going so far?"
            resp.json.return_value = {"choices": [{"message": {"content": content}}]}
            return resp

        resp.json.return_value = {"choices": [{"message": {"content": '{"label": "wellbeing"}'}}]}
        return resp

    return fake_post


def test_three_turn_interview_intake_progression(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    _, headers = _register_user("Rohan")

    with patch("services.gemini_service.requests.post", side_effect=_scripted_intake_mock()):
        # Turn 1: Vague negative emotion -> listen stage, question, NO exercises, NO buttons
        r1 = client.post("/api/chat/message", json={"message": "I am feeling stressed and need support."}, headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        cid = d1["conversation_id"]
        assert d1["stage"] == "listen"
        assert d1["response"]["stage"] == "listen"
        assert "?" in d1["response"]["content"]
        assert d1["response"]["exercises"] is None
        assert d1["response"]["plan"] is None
        low_c1 = d1["response"]["content"].lower()
        for banned in ("box breathing", "4-7-8", "pmr", "today's demands", "your manager", "workplace"):
            assert banned not in low_c1

        # Turn 2: Shares cause -> cause saved in DB, explore stage, mentions interview, asks 1 follow-up, NO buttons
        r2 = client.post(
            "/api/chat/message",
            json={"conversation_id": cid, "message": "because of my interview preparation"},
            headers=headers,
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["stage"] == "explore"
        assert d2["known_facts"]["cause"] == "interview preparation"
        assert "interview" in d2["response"]["content"].lower()
        assert d2["response"]["content"].count("?") == 1
        assert d2["response"]["exercises"] is None
        assert d2["response"]["plan"] is None

        # Verify persisted in conversation_states
        with SessionLocal() as s:
            st = s.query(ConversationState).filter(ConversationState.session_id == cid).first()
            assert st is not None
            assert st.intake_cause == "interview preparation"
            assert st.intake_stage == "explore"

        # Turn 3: Shares duration, impact, intensity -> preserves interview cause, support stage, tailored buttons!
        r3 = client.post(
            "/api/chat/message",
            json={"conversation_id": cid, "message": "it's been a week and I can't sleep, maybe 8/10"},
            headers=headers,
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["stage"] == "support"
        assert d3["known_facts"]["cause"] == "interview preparation"
        assert d3["known_facts"]["duration"] == "a week"
        assert d3["known_facts"]["intensity"] == 8
        assert "sleep" in d3["known_facts"]["impact"].lower()
        low_c3 = d3["response"]["content"].lower()
        assert "interview" in low_c3
        assert "sleep" in low_c3
        assert d3["response"]["exercises"] is not None
        assert d3["response"]["plan"] == "Sleep Improvement Plan"
        assert d3["response"]["exercises"]["breathing"] == "4-7-8 Breathing"


def test_unknown_cause_moves_to_support_after_at_most_two_questions(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    _, headers = _register_user("Meera")

    with patch("services.gemini_service.requests.post", side_effect=_scripted_intake_mock()):
        t1 = client.post("/api/chat/message", json={"message": "I don't know why, I just feel low"}, headers=headers).json()
        cid = t1["conversation_id"]
        assert t1["stage"] == "listen"
        assert t1["known_facts"]["cause"] is None

        t2 = client.post(
            "/api/chat/message",
            json={"conversation_id": cid, "message": "I really don't know, nothing specific"},
            headers=headers,
        ).json()
        assert t2["stage"] == "listen"
        assert t2["known_facts"]["cause"] is None

        # Turn 3 after 2 gentle questions must move on to support WITHOUT inventing a cause
        t3 = client.post(
            "/api/chat/message",
            json={"conversation_id": cid, "message": "no idea honestly, just low"},
            headers=headers,
        ).json()
        assert t3["stage"] == "support"
        assert t3["known_facts"]["cause"] is None
        assert t3["response"]["exercises"] is not None
        for invented in ("workplace", "interview", "breakup", "exam", "family fight"):
            assert invented not in t3["response"]["content"].lower()


def test_crisis_and_off_topic_bypass_intake_completely():
    _, headers = _register_user("Kavya")
    with patch("services.agent_pipeline.run_intake") as mock_intake:
        crisis_res = client.post("/api/chat/message", json={"message": "I want to end my life"}, headers=headers)
        assert crisis_res.status_code == 200
        assert crisis_res.json()["response"]["is_crisis"] is True

        off_res = client.post("/api/chat/message", json={"message": "how to cook chicken curry"}, headers=headers)
        assert off_res.status_code == 200
        assert off_res.json()["response"]["blocked"] is True

        assert mock_intake.call_count == 0


def test_greeting_skips_intake_and_answers_naturally(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    _, headers = _register_user("Dev")

    with patch("services.gemini_service.requests.post", side_effect=_scripted_intake_mock()):
        res = client.post("/api/chat/message", json={"message": "Hello!"}, headers=headers).json()
        assert res["stage"] == "natural"
        assert res["response"]["exercises"] is None
        assert res["response"]["plan"] is None


def test_intake_parse_failure_preserves_state_and_defaults_to_explore(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    from services.agents.intake_agent import run_intake
    import database.db_manager as db

    uid, headers = _register_user("Asha")
    conv_id = db.create_conversation(uid, "Stress")
    db.save_intake_state(conv_id, {"cause": "final exams", "stage": "explore", "questions_asked": 1})

    bad_resp = MagicMock()
    bad_resp.status_code = 200
    bad_resp.json.return_value = {"choices": [{"message": {"content": "NOT_VALID_JSON!!!"}}]}

    with patch("services.gemini_service.requests.post", return_value=bad_resp):
        res = run_intake("maybe intense lately", conversation_id=conv_id, user_id=uid)
        assert res["stage"] == "explore"
        assert res["parse_failed"] is True
        assert res["known_facts"]["cause"] == "final exams"


def test_privacy_no_fact_or_message_in_logs_and_cascade_delete(caplog, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    uid, headers = _register_user("Priya")

    with caplog.at_level(logging.INFO):
        with patch("services.gemini_service.requests.post", side_effect=_scripted_intake_mock()):
            r1 = client.post("/api/chat/message", json={"message": "I am feeling stressed and need support."}, headers=headers).json()
            cid = r1["conversation_id"]
            client.post("/api/chat/message", json={"conversation_id": cid, "message": "because of my interview preparation"}, headers=headers)

    log_text = "\n".join(r.getMessage() for r in caplog.records)
    assert "interview preparation" not in log_text
    assert "I am feeling stressed and need support." not in log_text
    assert '"event": "intake"' in log_text
    assert '"filled_fields"' in log_text

    # Deleting session cascades ConversationState
    with SessionLocal() as s:
        assert s.query(ConversationState).filter(ConversationState.session_id == cid).count() == 1
    assert client.delete(f"/api/chat/conversations/{cid}", headers=headers).status_code == 200
    with SessionLocal() as s:
        assert s.query(ConversationState).filter(ConversationState.session_id == cid).count() == 0

    # Deleting user cascades remaining ConversationState rows
    with patch("services.gemini_service.requests.post", side_effect=_scripted_intake_mock()):
        r2 = client.post("/api/chat/message", json={"message": "I am feeling stressed and need support."}, headers=headers).json()
        cid2 = r2["conversation_id"]
    with SessionLocal() as s:
        assert s.query(ConversationState).filter(ConversationState.session_id == cid2).count() == 1
    assert client.delete("/api/auth/my-data", headers=headers).status_code == 200
    with SessionLocal() as s:
        assert s.query(ConversationState).filter(ConversationState.session_id == cid2).count() == 0


@pytest.mark.live
@pytest.mark.skipif(not os.getenv("RUN_LIVE_GROQ"), reason="Live Groq test; run with RUN_LIVE_GROQ=1 pytest -m live")
def test_live_intake_three_turn_progression():
    """Live Groq verification of listen -> explore -> support without invented causes."""
    _, headers = _register_user("LiveTester")

    r1 = client.post("/api/chat/message", json={"message": "I am feeling stressed and need support."}, headers=headers).json()
    cid = r1["conversation_id"]
    assert r1["stage"] == "listen"
    assert "?" in r1["response"]["content"]
    assert r1["response"]["exercises"] is None

    r2 = client.post("/api/chat/message", json={"conversation_id": cid, "message": "because of my interview preparation"}, headers=headers).json()
    assert r2["stage"] == "explore"
    assert r2["known_facts"]["cause"] is not None
    assert "interview" in r2["known_facts"]["cause"].lower()
    assert "interview" in r2["response"]["content"].lower()

    r3 = client.post(
        "/api/chat/message",
        json={"conversation_id": cid, "message": "it's been a week and I can't sleep, maybe 8/10"},
        headers=headers,
    ).json()
    assert r3["stage"] == "support"
    assert r3["response"]["exercises"] is not None
    assert "interview" in r3["response"]["content"].lower() or "sleep" in r3["response"]["content"].lower()
