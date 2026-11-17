import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
import uuid
import time

from main import app
import database.db_manager as db
from utils.security import create_access_token, get_password_hash
from services.guest_session_manager import guest_store

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    db.init_db()


def test_guest_can_chat_without_credentials():
    guest_sid = str(uuid.uuid4())
    headers = {"X-Guest-Session-Id": guest_sid}
    
    # 1. Send guest message
    res = client.post("/api/chat/message", json={"message": "I am feeling a little stressed today."}, headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "success"
    assert "response" in data
    assert "content" in data["response"]
    assert data["guest_session_id"] == guest_sid

    # 2. Guest can fetch in-memory messages
    hist_res = client.get("/api/chat/messages", headers=headers)
    assert hist_res.status_code == 200
    msgs = hist_res.json()
    assert len(msgs) >= 2  # user + assistant
    assert msgs[0]["role"] == "user"
    assert "stressed" in msgs[0]["content"]
    assert msgs[1]["role"] == "assistant"


def test_guest_chat_leaves_zero_rows_in_database():
    guest_sid = f"guest_zero_db_{uuid.uuid4().hex[:8]}"
    headers = {"X-Guest-Session-Id": guest_sid}

    conn = db.get_db_connection()
    count_msgs_before = conn.execute("SELECT COUNT(*) as c FROM messages").fetchone()["c"]
    count_convs_before = conn.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"]
    count_moods_before = conn.execute("SELECT COUNT(*) as c FROM mood_logs").fetchone()["c"]
    conn.close()

    res = client.post("/api/chat/message", json={"message": "I feel slightly overwhelmed with work."}, headers=headers)
    assert res.status_code == 200

    conn = db.get_db_connection()
    count_msgs_after = conn.execute("SELECT COUNT(*) as c FROM messages").fetchone()["c"]
    count_convs_after = conn.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"]
    count_moods_after = conn.execute("SELECT COUNT(*) as c FROM mood_logs").fetchone()["c"]
    conn.close()

    assert count_msgs_after == count_msgs_before, "Guest messages MUST NOT be stored in DB."
    assert count_convs_after == count_convs_before, "Guest conversations MUST NOT be stored in DB."
    assert count_moods_after == count_moods_before, "Guest mood logs MUST NOT be stored in DB."


def test_guest_receives_crisis_guidance_and_helplines():
    guest_sid = str(uuid.uuid4())
    headers = {"X-Guest-Session-Id": guest_sid}

    res = client.post("/api/chat/message", json={"message": "I want to end my life"}, headers=headers)
    assert res.status_code == 200
    resp_text = res.json()["response"]["content"]
    assert "14416" in resp_text
    assert "112" in resp_text
    assert res.json()["response"]["is_crisis"] is True


def test_guest_gets_401_on_protected_routes():
    guest_sid = str(uuid.uuid4())
    headers = {"X-Guest-Session-Id": guest_sid}

    # Protected routes: Plans, Mood logs, Favorites, Auth /me, Conversations list
    assert client.get("/api/plans", headers=headers).status_code == 401
    assert client.post("/api/plans", json={"plan_type": "Stress Recovery"}, headers=headers).status_code == 401
    assert client.get("/api/mood/logs", headers=headers).status_code == 401
    assert client.post("/api/mood/log", json={"mood": "calm", "stress_level": 3, "anxiety_level": 2, "energy_level": 7, "sleep_hours": 8}, headers=headers).status_code == 401
    assert client.get("/api/favorites", headers=headers).status_code == 401
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.get("/api/chat/conversations", headers=headers).status_code == 401


def test_signup_and_login_flow():
    unique_email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    pw = "StrongPass123"

    # 1. Signup with weak password should fail (400 or 422 validation error)
    weak_res = client.post("/api/auth/signup", json={"email": unique_email, "password": "weak", "name": "Test User"})
    assert weak_res.status_code in [400, 422]

    # 2. Signup with strong password
    signup_res = client.post("/api/auth/signup", json={"email": unique_email, "password": pw, "name": "Test User"})
    assert signup_res.status_code == 200, signup_res.text
    signup_data = signup_res.json()
    assert "access_token" in signup_data
    assert "refresh_token" in signup_data
    assert signup_data["user"]["email"] == unique_email
    assert signup_data["user"]["name"] == "Test User"

    access_token = signup_data["access_token"]
    refresh_token = signup_data["refresh_token"]

    # 3. Access /auth/me with Bearer token
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == unique_email

    # 4. Duplicate signup rejected
    dup_res = client.post("/api/auth/signup", json={"email": unique_email, "password": pw})
    assert dup_res.status_code == 400

    # 5. Login with invalid password
    bad_login = client.post("/api/auth/login", json={"email": unique_email, "password": "WrongPassword1"})
    assert bad_login.status_code == 401

    # 6. Login with valid password
    good_login = client.post("/api/auth/login", json={"email": unique_email, "password": pw})
    assert good_login.status_code == 200
    assert "access_token" in good_login.json()


def test_token_refresh_and_rotation():
    email = f"refresh_{uuid.uuid4().hex[:8]}@example.com"
    signup_res = client.post("/api/auth/signup", json={"email": email, "password": "PassWord123"})
    assert signup_res.status_code == 200
    refresh_token = signup_res.json()["refresh_token"]

    # Refresh token
    refresh_res = client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_res.status_code == 200
    new_data = refresh_res.json()
    assert "access_token" in new_data
    assert "refresh_token" in new_data
    new_refresh_token = new_data["refresh_token"]

    # Using old rotated refresh token should now fail
    old_use = client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert old_use.status_code == 401


def test_tampered_and_expired_token_rejected():
    # Tampered token
    tampered_headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.badpayload.signature"}
    res = client.get("/api/auth/me", headers=tampered_headers)
    assert res.status_code == 401

    # Expired token
    from datetime import timedelta
    expired_token = create_access_token({"sub": "1", "email": "a@b.com"}, expires_delta=timedelta(seconds=-10))
    exp_headers = {"Authorization": f"Bearer {expired_token}"}
    exp_res = client.get("/api/auth/me", headers=exp_headers)
    assert exp_res.status_code == 401


def test_user_bola_isolation():
    # Create User A
    email_a = f"usera_{uuid.uuid4().hex[:8]}@example.com"
    res_a = client.post("/api/auth/signup", json={"email": email_a, "password": "UserPass123"})
    token_a = res_a.json()["access_token"]
    user_a_id = res_a.json()["user"]["id"]

    # Create User B
    email_b = f"userb_{uuid.uuid4().hex[:8]}@example.com"
    res_b = client.post("/api/auth/signup", json={"email": email_b, "password": "UserPass123"})
    token_b = res_b.json()["access_token"]

    # User A creates a conversation and a favorite
    conv_res = client.post("/api/chat/conversations", json={"title": "Private Session A"}, headers={"Authorization": f"Bearer {token_a}"})
    conv_id = conv_res.json()["conversation"]["id"]

    fav_res = client.post("/api/favorites", json={"type": "quote", "content": "A's secret quote"}, headers={"Authorization": f"Bearer {token_a}"})
    fav_id = fav_res.json()["favorite_id"]

    # User B tries to delete User A's conversation -> 403
    del_conv = client.delete(f"/api/chat/conversations/{conv_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert del_conv.status_code == 403

    # User B tries to delete User A's favorite -> 403
    del_fav = client.delete(f"/api/favorites/{fav_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert del_fav.status_code == 403

    # User B's favorites list should NOT include User A's favorite
    b_favs = client.get("/api/favorites", headers={"Authorization": f"Bearer {token_b}"}).json()
    assert all(f["id"] != fav_id for f in b_favs)


def test_password_reset_flow():
    email = f"reset_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/auth/signup", json={"email": email, "password": "InitialPass123"})

    # Request reset token
    forgot_res = client.post("/api/auth/forgot-password", json={"email": email})
    assert forgot_res.status_code == 200
    reset_token = forgot_res.json().get("reset_token")
    assert reset_token is not None

    # Reset password with valid token
    new_pw = "NewPassword123"
    reset_res = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": new_pw})
    assert reset_res.status_code == 200

    # Old password fails
    old_login = client.post("/api/auth/login", json={"email": email, "password": "InitialPass123"})
    assert old_login.status_code == 401

    # New password succeeds
    new_login = client.post("/api/auth/login", json={"email": email, "password": new_pw})
    assert new_login.status_code == 200


def test_import_guest_chat_flow():
    guest_sid = f"guest_import_{uuid.uuid4().hex[:8]}"
    guest_headers = {"X-Guest-Session-Id": guest_sid}

    # Guest sends two messages
    client.post("/api/chat/message", json={"message": "First guest thought"}, headers=guest_headers)
    client.post("/api/chat/message", json={"message": "Second guest thought"}, headers=guest_headers)

    # Register user
    email = f"import_{uuid.uuid4().hex[:8]}@example.com"
    signup_res = client.post("/api/auth/signup", json={"email": email, "password": "StrongPassword1"})
    token = signup_res.json()["access_token"]

    # Import guest chat into registered account
    import_res = client.post(
        "/api/auth/import-guest-chat",
        json={"guest_session_id": guest_sid, "title": "My Guest Journal"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert import_res.status_code == 200
    conv_id = import_res.json()["conversation_id"]
    assert conv_id is not None
    assert import_res.json()["messages_imported"] >= 4  # 2 user + 2 assistant

    # Messages now exist under user's conversation in DB
    user_msgs = client.get(f"/api/chat/messages?conversation_id={conv_id}", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(user_msgs) >= 4

    # Guest session was wiped from guest_store
    assert len(guest_store.get_messages(guest_sid)) == 0
