import pytest
from fastapi.testclient import TestClient
from main import app
import database.db_manager as db

@pytest.fixture
def client():
    # Initialize the test database schema
    db.init_db()
    return TestClient(app)

@pytest.fixture
def test_users(client):
    """Creates two distinct test users with JWT tokens."""
    import uuid
    res1 = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "age": 25,
            "occupation": "Designer",
            "email": f"alice_{uuid.uuid4().hex[:8]}@example.com",
            "password": "Password123",
        },
    )
    assert res1.status_code == 200
    d1 = res1.json()
    user_a = {**d1["user"], "access_token": d1["access_token"]}

    res2 = client.post(
        "/api/auth/register",
        json={
            "name": "Bob",
            "age": 30,
            "occupation": "Engineer",
            "email": f"bob_{uuid.uuid4().hex[:8]}@example.com",
            "password": "Password123",
        },
    )
    assert res2.status_code == 200
    d2 = res2.json()
    user_b = {**d2["user"], "access_token": d2["access_token"]}

    return user_a, user_b

def test_unauthenticated_requests_rejected(client):
    """Verify that protected endpoints reject requests lacking user credentials."""
    assert client.get("/api/chat/conversations").status_code == 401
    assert client.get("/api/mood/logs").status_code == 401
    assert client.get("/api/plans").status_code == 401
    assert client.get("/api/favorites").status_code == 401
    assert client.delete("/api/auth/my-data").status_code == 401

def test_user_session_isolation(client, test_users):
    """Verify that User B cannot read or tamper with User A's data."""
    user_a, user_b = test_users
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # User A creates a conversation
    conv_res = client.post("/api/chat/conversations", json={"title": "Alice's Secret Chat"}, headers=headers_a)
    assert conv_res.status_code == 200
    conv_id = conv_res.json()["conversation"]["id"]

    # User B lists conversations -> must NOT see Alice's chat
    bob_convs = client.get("/api/chat/conversations", headers=headers_b).json()
    assert all(c["id"] != conv_id for c in bob_convs)

    # User B tries to read Alice's messages -> 403 Forbidden
    read_res = client.get(f"/api/chat/messages?conversation_id={conv_id}", headers=headers_b)
    assert read_res.status_code == 403

    # User B tries to delete Alice's conversation -> 403 Forbidden
    del_res = client.delete(f"/api/chat/conversations/{conv_id}", headers=headers_b)
    assert del_res.status_code == 403

    # User A logs mood
    mood_res = client.post("/api/mood/log", json={
        "mood": "calm", "stress_level": 2, "anxiety_level": 1, "energy_level": 8, "sleep_hours": 7.5
    }, headers=headers_a)
    assert mood_res.status_code == 200

    # User B fetches mood logs -> Alice's logs must not be included
    bob_logs = client.get("/api/mood/logs", headers=headers_b).json()
    assert len(bob_logs["logs"]) == 0

    # User A adds a favorite item
    fav_res = client.post("/api/favorites", json={"type": "exercise", "content": "4-7-8 Breathing"}, headers=headers_a)
    assert fav_res.status_code == 200
    fav_id = fav_res.json()["favorite_id"]

    # User B gets favorites -> should be empty
    bob_favs = client.get("/api/favorites", headers=headers_b).json()
    assert all(f["id"] != fav_id for f in bob_favs)

    # User B tries to delete Alice's favorite -> 403 Forbidden
    del_fav_res = client.delete(f"/api/favorites/{fav_id}", headers=headers_b)
    assert del_fav_res.status_code == 403

    # User A creates a wellness plan -> User B cannot view, edit, or delete it
    plan_res = client.post("/api/plans", json={"plan_type": "Stress Recovery Plan"}, headers=headers_a)
    assert plan_res.status_code == 200
    plan_id = plan_res.json()["plan_id"]

    bob_plans = client.get("/api/plans", headers=headers_b).json()
    assert all(p["id"] != plan_id for p in bob_plans)
    assert client.put(f"/api/plans/{plan_id}", json={"tasks": [{"task": "hack", "done": True}]}, headers=headers_b).status_code == 403
    assert client.delete(f"/api/plans/{plan_id}", headers=headers_b).status_code == 403

def test_bola_protection_on_profile_endpoints(client, test_users):
    """Verify BOLA protection prevents User B from deleting or exporting User A's profile."""
    user_a, user_b = test_users
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # User B attempts to delete User A's profile
    attack_del = client.delete(f"/api/auth/profile/{user_a['id']}", headers=headers_b)
    assert attack_del.status_code == 403

    # User B attempts to export User A's data
    attack_export = client.get(f"/api/auth/export/{user_a['id']}", headers=headers_b)
    assert attack_export.status_code == 403

def test_delete_my_data_endpoint(client, test_users):
    """Verify that a user can purge all their data cleanly."""
    user_a, _ = test_users
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}

    # User A creates content
    client.post("/api/chat/conversations", json={"title": "To be purged"}, headers=headers_a)
    client.post("/api/mood/log", json={
        "mood": "neutral", "stress_level": 4, "anxiety_level": 3, "energy_level": 5, "sleep_hours": 6.0
    }, headers=headers_a)

    # Delete all data
    del_res = client.delete("/api/auth/my-data", headers=headers_a)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"

    # User A profile no longer exists
    assert db.get_user_by_id(user_a["id"]) is None

def test_privacy_notice_endpoint(client):
    """Verify privacy notice is publicly accessible."""
    res = client.get("/api/auth/privacy-notice")
    assert res.status_code == 200
    assert "data_storage" in res.json()
    assert "user_control" in res.json()
