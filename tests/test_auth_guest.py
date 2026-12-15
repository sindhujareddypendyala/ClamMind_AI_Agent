import uuid
from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient

from main import app
import database.db_manager as db
from database.session import SessionLocal
from database.models import User, ChatSession, Message, Mood, RefreshToken
from utils.security import create_access_token


@pytest.fixture(autouse=True)
def setup_db():
    db.init_db()


def test_every_route_requires_authentication():
    client = TestClient(app)
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/chat/conversations").status_code == 401
    assert client.post("/api/chat/conversations", json={"title": "Test"}).status_code == 401
    assert client.get("/api/chat/messages?conversation_id=1").status_code == 401
    assert client.post("/api/chat/message", json={"message": "Hello"}).status_code == 401
    assert client.get("/api/plans").status_code == 401
    assert client.post("/api/plans", json={"plan_type": "Stress Recovery"}).status_code == 401
    assert client.get("/api/mood/logs").status_code == 401
    assert client.post(
        "/api/mood/log",
        json={"mood": "calm", "stress_level": 3, "anxiety_level": 2, "energy_level": 7, "sleep_hours": 8},
    ).status_code == 401
    assert client.get("/api/favorites").status_code == 401
    assert client.post("/api/voice/tts", json={"text": "hello"}).status_code == 401


def test_register_login_and_httponly_cookie_refresh():
    client = TestClient(app)
    unique_email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    pw = "StrongPass123"

    # Weak password rejected
    weak_res = client.post(
        "/api/auth/register",
        json={"name": "Test User", "age": 24, "occupation": "Student", "email": unique_email, "password": "weak"},
    )
    assert weak_res.status_code in [400, 422]

    # Invalid email rejected
    bad_email_res = client.post(
        "/api/auth/register",
        json={"name": "Test User", "age": 24, "occupation": "Student", "email": "not-an-email", "password": pw},
    )
    assert bad_email_res.status_code == 400

    # Valid registration sets httpOnly refresh_token cookie and returns access_token in body
    reg_res = client.post(
        "/api/auth/register",
        json={"name": "Test User", "age": 24, "occupation": "Developer", "email": unique_email, "password": pw},
    )
    assert reg_res.status_code == 200, reg_res.text
    reg_data = reg_res.json()
    assert "access_token" in reg_data
    assert "refresh_token" not in reg_data  # Never expose refresh token in JSON body
    assert reg_data["user"]["email"] == unique_email
    assert reg_data["user"]["name"] == "Test User"
    assert reg_data["user"]["age"] == 24
    assert reg_data["user"]["occupation"] == "Developer"
    assert reg_data["user"]["is_guest"] is False
    assert "refresh_token" in client.cookies

    access_token = reg_data["access_token"]

    # /me succeeds with Bearer token
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == unique_email

    # Duplicate email fails
    dup_res = client.post(
        "/api/auth/register",
        json={"name": "Dup", "age": 20, "occupation": "QA", "email": unique_email, "password": pw},
    )
    assert dup_res.status_code == 400

    # Refresh rotates cookie and issues new access token
    first_cookie = client.cookies.get("refresh_token")
    ref_res = client.post("/api/auth/refresh")
    assert ref_res.status_code == 200, ref_res.text
    assert "access_token" in ref_res.json()
    second_cookie = client.cookies.get("refresh_token")
    assert second_cookie and second_cookie != first_cookie

    # Login with wrong email or wrong password returns generic error
    bad_pw = client.post("/api/auth/login", json={"email": unique_email, "password": "WrongPassword1"})
    bad_email = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": pw})
    assert bad_pw.status_code == 401
    assert bad_email.status_code == 401
    assert bad_pw.json()["detail"] == bad_email.json()["detail"] == "Invalid email or password."

    # Login with valid password succeeds
    good_login = client.post("/api/auth/login", json={"email": unique_email, "password": pw})
    assert good_login.status_code == 200
    assert "access_token" in good_login.json()

    # Logout revokes refresh token and clears cookie
    out_res = client.post("/api/auth/logout")
    assert out_res.status_code == 200
    assert client.post("/api/auth/refresh").status_code == 401


def test_try_demo_temporary_guest_isolation_and_purge():
    c1 = TestClient(app)
    c2 = TestClient(app)

    d1 = c1.post("/api/auth/demo")
    d2 = c2.post("/api/auth/demo")
    assert d1.status_code == 200
    assert d2.status_code == 200

    u1 = d1.json()["user"]
    u2 = d2.json()["user"]
    t1 = d1.json()["access_token"]
    t2 = d2.json()["access_token"]

    assert u1["is_guest"] is True
    assert u2["is_guest"] is True
    assert u1["id"] != u2["id"]  # Separate temporary accounts, never shared

    # Demo user 1 creates a conversation
    conv = c1.post(
        "/api/chat/conversations",
        json={"title": "Demo 1 Private Session"},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert conv.status_code == 200
    conv_id = conv.json()["conversation"]["id"]

    # Demo user 2 cannot see or access Demo user 1's conversation
    assert all(c["id"] != conv_id for c in c2.get("/api/chat/conversations", headers={"Authorization": f"Bearer {t2}"}).json())
    assert c2.get(f"/api/chat/messages?conversation_id={conv_id}", headers={"Authorization": f"Bearer {t2}"}).status_code == 403

    # Simulate expiry of Demo user 1 and confirm auto-purge
    with SessionLocal() as s:
        guest_row = s.query(User).filter(User.id == u1["id"]).first()
        guest_row.guest_expires_at = datetime.utcnow() - timedelta(minutes=5)
        s.commit()

    expired_res = c1.get("/api/auth/me", headers={"Authorization": f"Bearer {t1}"})
    assert expired_res.status_code == 401
    assert db.get_user_by_id(u1["id"]) is None


def test_tampered_and_expired_token_rejected():
    client = TestClient(app)
    tampered_headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.badpayload.signature"}
    assert client.get("/api/auth/me", headers=tampered_headers).status_code == 401

    expired_token = create_access_token({"sub": "1", "role": "user"}, expires_delta=timedelta(seconds=-10))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401


def test_user_bola_isolation_and_cascading_delete():
    client_a = TestClient(app)
    client_b = TestClient(app)

    res_a = client_a.post(
        "/api/auth/register",
        json={"name": "Alice", "age": 25, "occupation": "Designer", "email": f"a_{uuid.uuid4().hex[:8]}@example.com", "password": "UserPass123"},
    )
    res_b = client_b.post(
        "/api/auth/register",
        json={"name": "Bob", "age": 28, "occupation": "Engineer", "email": f"b_{uuid.uuid4().hex[:8]}@example.com", "password": "UserPass123"},
    )
    token_a = res_a.json()["access_token"]
    token_b = res_b.json()["access_token"]
    user_a_id = res_a.json()["user"]["id"]

    # User A creates conversation, message, mood, and favorite
    conv_res = client_a.post("/api/chat/conversations", json={"title": "Private A"}, headers={"Authorization": f"Bearer {token_a}"})
    conv_id = conv_res.json()["conversation"]["id"]
    client_a.post("/api/chat/message", json={"conversation_id": conv_id, "message": "I am feeling stressed"}, headers={"Authorization": f"Bearer {token_a}"})
    fav_res = client_a.post("/api/favorites", json={"type": "quote", "content": "A's secret quote"}, headers={"Authorization": f"Bearer {token_a}"})
    fav_id = fav_res.json()["favorite_id"]

    # User B cannot access or delete User A's data
    assert client_b.delete(f"/api/chat/conversations/{conv_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
    assert client_b.delete(f"/api/favorites/{fav_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
    assert all(f["id"] != fav_id for f in client_b.get("/api/favorites", headers={"Authorization": f"Bearer {token_b}"}).json())

    # User A triggers account deletion -> cascades across all tables
    del_res = client_a.delete("/api/auth/my-data", headers={"Authorization": f"Bearer {token_a}"})
    assert del_res.status_code == 200

    with SessionLocal() as s:
        assert s.query(User).filter(User.id == user_a_id).count() == 0
        assert s.query(ChatSession).filter(ChatSession.user_id == user_a_id).count() == 0
        assert s.query(Message).filter(Message.session_id == conv_id).count() == 0
        assert s.query(Mood).filter(Mood.user_id == user_a_id).count() == 0
        assert s.query(RefreshToken).filter(RefreshToken.user_id == user_a_id).count() == 0


def test_session_auto_title_and_pagination():
    client = TestClient(app)
    res = client.post(
        "/api/auth/register",
        json={"name": "Paginate", "age": 22, "occupation": "Writer", "email": f"pag_{uuid.uuid4().hex[:8]}@example.com", "password": "UserPass123"},
    )
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    # Auto-title from first message (~40 chars)
    msg_res = client.post(
        "/api/chat/message",
        json={"message": "I am feeling really anxious about my upcoming technical interview preparation"},
        headers=headers,
    )
    assert msg_res.status_code == 200
    cid = msg_res.json()["conversation_id"]
    conv = db.get_conversation(cid)
    assert len(conv["title"]) <= 44
    assert "anxious" in conv["title"].lower()

    # Create extra sessions to verify pagination
    for i in range(4):
        client.post("/api/chat/conversations", json={"title": f"Session {i}"}, headers=headers)

    page1 = client.get("/api/chat/conversations?limit=2&offset=0", headers=headers)
    assert page1.status_code == 200
    assert len(page1.json()) == 2
    assert page1.headers.get("X-Total-Count") == "5"
    assert page1.headers.get("X-Has-More") == "true"

    page3 = client.get("/api/chat/conversations?limit=2&offset=4", headers=headers)
    assert len(page3.json()) == 1
    assert page3.headers.get("X-Has-More") == "false"


def test_off_topic_and_crisis_do_not_log_mood_stats():
    client = TestClient(app)
    res = client.post(
        "/api/auth/register",
        json={"name": "MoodGuard", "age": 22, "occupation": "Student", "email": f"mg_{uuid.uuid4().hex[:8]}@example.com", "password": "UserPass123"},
    )
    uid = res.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    # Off-topic query
    r1 = client.post("/api/chat/message", json={"message": "how to cook chicken curry recipe"}, headers=headers)
    assert r1.status_code == 200

    # Crisis query
    r2 = client.post("/api/chat/message", json={"message": "I want to end my life"}, headers=headers)
    assert r2.status_code == 200
    assert r2.json()["response"]["is_crisis"] is True

    # Neither should have written any mood rows
    with SessionLocal() as s:
        assert s.query(Mood).filter(Mood.user_id == uid).count() == 0


def test_password_reset_flow():
    client = TestClient(app)
    email = f"reset_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/auth/register",
        json={"name": "Resetter", "age": 25, "occupation": "Tester", "email": email, "password": "InitialPass123"},
    )

    forgot_res = client.post("/api/auth/forgot-password", json={"email": email})
    assert forgot_res.status_code == 200
    reset_token = forgot_res.json().get("reset_token")
    assert reset_token is not None

    new_pw = "NewPassword123"
    reset_res = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": new_pw})
    assert reset_res.status_code == 200

    assert client.post("/api/auth/login", json={"email": email, "password": "InitialPass123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": new_pw}).status_code == 200


def test_auth_login_rate_limiting():
    client = TestClient(app)
    statuses = []
    for _ in range(11):
        res = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
        statuses.append(res.status_code)
    assert 429 in statuses


def test_password_over_72_bytes_rejected():
    client = TestClient(app)
    long_pw = "A1" + ("x" * 71)  # 73 bytes
    res = client.post(
        "/api/auth/register",
        json={
            "name": "LongPass",
            "age": 25,
            "occupation": "Dev",
            "email": f"long_{uuid.uuid4().hex[:8]}@example.com",
            "password": long_pw,
        },
    )
    assert res.status_code == 400
    assert "72 bytes" in res.json()["detail"]

    # Multi-byte UTF-8 exceeding 72 bytes also rejected
    utf8_pw = "A1" + ("é" * 36)  # 2 + 72 = 74 UTF-8 bytes
    res2 = client.post(
        "/api/auth/register",
        json={
            "name": "UtfPass",
            "age": 25,
            "occupation": "Dev",
            "email": f"utf_{uuid.uuid4().hex[:8]}@example.com",
            "password": utf8_pw,
        },
    )
    assert res2.status_code == 400


def test_jwt_secret_fails_fast_in_production(monkeypatch):
    from utils.security import validate_jwt_config

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        validate_jwt_config()

    monkeypatch.setenv("JWT_SECRET", "too-short-secret")
    with pytest.raises(RuntimeError):
        validate_jwt_config()

    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    assert validate_jwt_config() == "a" * 32


def test_refresh_token_hashed_and_reuse_revokes_whole_chain():
    client = TestClient(app)
    email = f"chain_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"name": "ChainUser", "age": 26, "occupation": "Ops", "email": email, "password": "StrongPass123"},
    )
    assert reg.status_code == 200
    uid = reg.json()["user"]["id"]
    r1 = client.cookies.get("refresh_token")
    assert r1 is not None

    # Plaintext token must NEVER exist in DB; only its SHA-256 hash exists
    from utils.security import hash_token
    with SessionLocal() as s:
        rows = s.query(RefreshToken).filter(RefreshToken.user_id == uid).all()
        assert len(rows) == 1
        assert rows[0].token != r1
        assert rows[0].token == hash_token(r1)

    # Normal rotation: R1 -> R2
    ref1 = client.post("/api/auth/refresh")
    assert ref1.status_code == 200
    r2 = client.cookies.get("refresh_token")
    assert r2 and r2 != r1

    # Attacker replays revoked R1 -> rejected with 401 AND revokes whole chain (including R2!)
    replay_client = TestClient(app)
    replay_res = replay_client.post("/api/auth/refresh", cookies={"refresh_token": r1})
    assert replay_res.status_code == 401
    assert "reuse" in replay_res.json()["detail"].lower()

    # Legitimate user with R2 is now also rejected because entire chain was revoked
    legit_after = client.post("/api/auth/refresh", cookies={"refresh_token": r2})
    assert legit_after.status_code == 401


def test_demo_rate_limit_keys_on_first_x_forwarded_for_ip():
    client = TestClient(app)
    # 10 allowed calls from IP 203.0.113.10 behind Vercel proxy
    for i in range(10):
        r = client.post(
            "/api/auth/demo",
            headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.1"},
        )
        assert r.status_code == 200, f"Request {i} unexpectedly failed: {r.text}"

    # 11th call from same first X-Forwarded-For IP is rate limited
    blocked = client.post(
        "/api/auth/demo",
        headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.2"},
    )
    assert blocked.status_code == 429

    # Different client IP in X-Forwarded-For is NOT blocked
    other_ip = client.post(
        "/api/auth/demo",
        headers={"X-Forwarded-For": "203.0.113.99, 10.0.0.1"},
    )
    assert other_ip.status_code == 200


def test_logout_and_relogin_different_client_preserves_history(monkeypatch):
    """
    Acceptance check: Log out and log in again on a different browser/client ->
    persisted chat sessions and messages remain intact for that user.
    """
    monkeypatch.setenv("GROQ_API_KEY", "test_key_for_mock")
    from unittest.mock import MagicMock, patch

    email = f"persist_{uuid.uuid4().hex[:8]}@example.com"
    pw = "StrongPass123"

    browser_a = TestClient(app)
    reg = browser_a.post(
        "/api/auth/register",
        json={"name": "Meera", "age": 24, "occupation": "Analyst", "email": email, "password": pw},
    )
    assert reg.status_code == 200
    headers_a = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "I'm glad you shared that."}}]}

    with patch("services.gemini_service.requests.post", return_value=mock_resp):
        msg_res = browser_a.post(
            "/api/chat/message",
            json={"message": "I am feeling anxious about my presentation"},
            headers=headers_a,
        )
        assert msg_res.status_code == 200
        conv_id = msg_res.json()["conversation_id"]

    # Logout from Browser A
    assert browser_a.post("/api/auth/logout").status_code == 200

    # Log in from Browser B (brand new TestClient with empty cookie jar)
    browser_b = TestClient(app)
    login_b = browser_b.post("/api/auth/login", json={"email": email, "password": pw})
    assert login_b.status_code == 200
    headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

    sessions_b = browser_b.get("/api/chat/conversations", headers=headers_b).json()
    assert any(s["id"] == conv_id for s in sessions_b)

    msgs_b = browser_b.get(f"/api/chat/messages?conversation_id={conv_id}", headers=headers_b).json()
    assert len(msgs_b) == 2
    assert "presentation" in msgs_b[0]["content"]
