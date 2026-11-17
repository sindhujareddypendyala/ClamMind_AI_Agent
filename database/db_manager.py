import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "calmmind.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Create Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        age INTEGER,
        occupation TEXT,
        session_token TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Attempt to add session_token and auth columns for existing DBs
    auth_columns = [
        ("session_token", "TEXT"),
        ("email", "TEXT"),
        ("password_hash", "TEXT"),
        ("role", "TEXT DEFAULT 'user'"),
        ("is_verified", "INTEGER DEFAULT 0"),
        ("verification_token", "TEXT"),
        ("reset_token", "TEXT"),
        ("reset_token_expires", "TIMESTAMP")
    ]
    for col_name, col_type in auth_columns:
        try:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass

    # Unique index on email
    try:
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    except sqlite3.OperationalError:
        pass

    import secrets
    unseeded = cursor.execute("SELECT id FROM users WHERE session_token IS NULL").fetchall()
    for row in unseeded:
        cursor.execute("UPDATE users SET session_token = ? WHERE id = ?", (secrets.token_hex(24), row['id']))

    # Create Conversations Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        pinned INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Attempt to add pinned column for existing DBs
    try:
        cursor.execute("ALTER TABLE conversations ADD COLUMN pinned INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass

    # Create Messages Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
    )
    """)

    # Create Mood Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mood_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mood TEXT NOT NULL,
        stress_level INTEGER NOT NULL,
        anxiety_level INTEGER NOT NULL,
        energy_level INTEGER NOT NULL,
        sleep_hours REAL NOT NULL,
        trigger TEXT,
        notes TEXT,
        conversation_id INTEGER,
        emotion TEXT,
        wellness_score INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Attempt to alter table for existing databases
    try:
        cursor.execute("ALTER TABLE mood_logs ADD COLUMN conversation_id INTEGER")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE mood_logs ADD COLUMN emotion TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE mood_logs ADD COLUMN wellness_score INTEGER")
    except sqlite3.OperationalError:
        pass

    # Create Wellness Plans Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wellness_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        type TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        tasks_json TEXT NOT NULL,
        progress REAL DEFAULT 0.0,
        completed INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Create Favorites Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        type TEXT NOT NULL,
        content TEXT NOT NULL,
        saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Create Conversation States Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversation_states (
        conversation_id INTEGER PRIMARY KEY,
        current_topic TEXT,
        current_emotion TEXT,
        conversation_stage INTEGER DEFAULT 1,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
    )
    """)

    # Create Refresh Tokens Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS refresh_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        token TEXT UNIQUE NOT NULL,
        expires_at TIMESTAMP NOT NULL,
        revoked INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    conn.commit()
    conn.close()

# User Operations
def get_user():
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users ORDER BY id ASC LIMIT 1").fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_id(user_id):
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_token(token):
    if not token:
        return None
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE session_token = ?", (token,)).fetchone()
    conn.close()
    return dict(user) if user else None

def create_user(name, age, occupation, session_token=None):
    import secrets
    if not session_token:
        session_token = secrets.token_hex(24)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (name, age, occupation, session_token) VALUES (?, ?, ?, ?)",
        (name, age, occupation, session_token)
    )
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return user_id

def update_user(user_id, name, age, occupation):
    conn = get_db_connection()
    conn.execute(
        "UPDATE users SET name = ?, age = ?, occupation = ? WHERE id = ?",
        (name, age, occupation, user_id)
    )
    conn.commit()
    conn.close()

def delete_user_profile(user_id):
    conn = get_db_connection()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("""
        DELETE FROM conversation_states WHERE conversation_id IN (
            SELECT id FROM conversations WHERE user_id = ?
        )
    """, (user_id,))
    conn.execute("DELETE FROM favorites WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM wellness_plans WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM mood_logs WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)", (user_id,))
    conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

# Conversation Operations
def create_conversation(user_id, title):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
        (user_id, title)
    )
    conv_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return conv_id

def get_conversations(user_id):
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM conversations WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_conversation(conversation_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def delete_conversation(conversation_id):
    conn = get_db_connection()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
    conn.commit()
    conn.close()

def rename_conversation(conversation_id, new_title):
    conn = get_db_connection()
    conn.execute(
        "UPDATE conversations SET title = ? WHERE id = ?",
        (new_title, conversation_id)
    )
    conn.commit()
    conn.close()

def get_conversation_messages(conversation_id):
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC",
        (conversation_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_message(conversation_id, role, content):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
        (conversation_id, role, content)
    )
    msg_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return msg_id

# Mood Log Operations
def log_mood(user_id, mood, stress_level, anxiety_level, energy_level, sleep_hours, trigger, notes):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO mood_logs (user_id, mood, stress_level, anxiety_level, energy_level, sleep_hours, trigger, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, mood, stress_level, anxiety_level, energy_level, sleep_hours, trigger, notes))
    log_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return log_id

def log_auto_mood(user_id, conversation_id, emotion, wellness_score):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO mood_logs (user_id, conversation_id, emotion, mood, wellness_score, stress_level, anxiety_level, energy_level, sleep_hours)
        VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0)
    """, (user_id, conversation_id, emotion, emotion, wellness_score))
    log_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return log_id

def get_mood_logs(user_id, days=30):
    conn = get_db_connection()
    # Filter by user and optional date range
    rows = conn.execute("""
        SELECT * FROM mood_logs 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT ?
    """, (user_id, days)).fetchall()
    conn.close()
    # Reverse to make it chronological
    logs = [dict(row) for row in rows]
    logs.reverse()
    return logs

# Wellness Plan Operations
def create_wellness_plan(user_id, plan_type, title, description, tasks):
    conn = get_db_connection()
    cursor = conn.cursor()
    tasks_json = json.dumps(tasks)
    cursor.execute("""
        INSERT INTO wellness_plans (user_id, type, title, description, tasks_json, progress, completed)
        VALUES (?, ?, ?, ?, ?, 0.0, 0)
    """, (user_id, plan_type, title, description, tasks_json))
    plan_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return plan_id

def get_wellness_plans(user_id):
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM wellness_plans WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_wellness_plan(plan_id, tasks, progress, completed):
    conn = get_db_connection()
    tasks_json = json.dumps(tasks)
    conn.execute("""
        UPDATE wellness_plans 
        SET tasks_json = ?, progress = ?, completed = ? 
        WHERE id = ?
    """, (tasks_json, progress, completed, plan_id))
    conn.commit()
    conn.close()

def delete_wellness_plan(plan_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM wellness_plans WHERE id = ?", (plan_id,))
    conn.commit()
    conn.close()

# Favorites Operations
def add_favorite(user_id, fav_type, content):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO favorites (user_id, type, content) VALUES (?, ?, ?)",
        (user_id, fav_type, content)
    )
    fav_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return fav_id

def get_favorites(user_id):
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM favorites WHERE user_id = ? ORDER BY saved_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_favorite(fav_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM favorites WHERE id = ?", (fav_id,))
    conn.commit()
    conn.close()

# Export Data
def export_user_data(user_id):
    conn = get_db_connection()
    
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return None
    
    data = {
        "profile": dict(user),
        "conversations": [],
        "mood_logs": [],
        "wellness_plans": [],
        "favorites": []
    }
    
    # Conversations & Messages
    convs = conn.execute("SELECT * FROM conversations WHERE user_id = ?", (user_id,)).fetchall()
    for conv in convs:
        conv_dict = dict(conv)
        msgs = conn.execute("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC", (conv['id'],)).fetchall()
        conv_dict["messages"] = [dict(msg) for msg in msgs]
        data["conversations"].append(conv_dict)
        
    # Mood logs
    moods = conn.execute("SELECT * FROM mood_logs WHERE user_id = ? ORDER BY created_at ASC", (user_id,)).fetchall()
    data["mood_logs"] = [dict(mood) for mood in moods]
    
    # Wellness plans
    plans = conn.execute("SELECT * FROM wellness_plans WHERE user_id = ?", (user_id,)).fetchall()
    data["wellness_plans"] = [dict(plan) for plan in plans]
    
    # Favorites
    favs = conn.execute("SELECT * FROM favorites WHERE user_id = ?", (user_id,)).fetchall()
    data["favorites"] = [dict(fav) for fav in favs]
    
    conn.close()
    return data

def get_conversation_state(conversation_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM conversation_states WHERE conversation_id = ?", (conversation_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def save_conversation_state(conversation_id, current_topic, current_emotion, conversation_stage):
    conn = get_db_connection()
    cursor = conn.cursor()
    row = conn.execute("SELECT 1 FROM conversation_states WHERE conversation_id = ?", (conversation_id,)).fetchone()
    if row:
        cursor.execute("""
            UPDATE conversation_states 
            SET current_topic = ?, current_emotion = ?, conversation_stage = ?, updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = ?
        """, (current_topic, current_emotion, conversation_stage, conversation_id))
    else:
        cursor.execute("""
            INSERT INTO conversation_states (conversation_id, current_topic, current_emotion, conversation_stage)
            VALUES (?, ?, ?, ?)
        """, (conversation_id, current_topic, current_emotion, conversation_stage))
    conn.commit()
    conn.close()

# Authentication & Account Operations
def get_user_by_email(email: str):
    if not email:
        return None
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),)).fetchone()
    conn.close()
    return dict(user) if user else None

def create_auth_user(email: str, password_hash: str, name: str = "", age: int = 20, occupation: str = "", role: str = "user", verification_token: str = None):
    import secrets
    session_token = secrets.token_hex(24)
    display_name = name.strip() if name and name.strip() else email.split("@")[0]
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (email, password_hash, name, age, occupation, role, session_token, verification_token, is_verified)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
    """, (email.strip().lower(), password_hash, display_name, age, occupation.strip() if occupation else "", role, session_token, verification_token))
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return user_id

def update_user_password(user_id: int, password_hash: str):
    conn = get_db_connection()
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
    conn.commit()
    conn.close()

def store_refresh_token(user_id: int, token: str, expires_at):
    conn = get_db_connection()
    cursor = conn.cursor()
    exp_str = expires_at.isoformat() if hasattr(expires_at, 'isoformat') else str(expires_at)
    cursor.execute("""
        INSERT INTO refresh_tokens (user_id, token, expires_at)
        VALUES (?, ?, ?)
    """, (user_id, token, exp_str))
    conn.commit()
    conn.close()

def get_valid_refresh_token(token: str):
    if not token:
        return None
    conn = get_db_connection()
    row = conn.execute("""
        SELECT * FROM refresh_tokens 
        WHERE token = ? AND revoked = 0 AND expires_at > CURRENT_TIMESTAMP
    """, (token,)).fetchone()
    conn.close()
    return dict(row) if row else None

def revoke_refresh_token(token: str):
    conn = get_db_connection()
    conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE token = ?", (token,))
    conn.commit()
    conn.close()

def revoke_all_user_refresh_tokens(user_id: int):
    conn = get_db_connection()
    conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def set_reset_token(user_id: int, reset_token: str, expires_at):
    conn = get_db_connection()
    exp_str = expires_at.isoformat() if hasattr(expires_at, 'isoformat') else str(expires_at)
    conn.execute("""
        UPDATE users SET reset_token = ?, reset_token_expires = ? WHERE id = ?
    """, (reset_token, exp_str, user_id))
    conn.commit()
    conn.close()

def get_user_by_reset_token(reset_token: str):
    if not reset_token:
        return None
    conn = get_db_connection()
    user = conn.execute("""
        SELECT * FROM users WHERE reset_token = ? AND reset_token_expires > CURRENT_TIMESTAMP
    """, (reset_token,)).fetchone()
    conn.close()
    return dict(user) if user else None

def clear_reset_token(user_id: int):
    conn = get_db_connection()
    conn.execute("UPDATE users SET reset_token = NULL, reset_token_expires = NULL WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

def verify_user_email(token: str) -> bool:
    if not token:
        return False
    conn = get_db_connection()
    user = conn.execute("SELECT id FROM users WHERE verification_token = ?", (token,)).fetchone()
    if user:
        conn.execute("UPDATE users SET is_verified = 1, verification_token = NULL WHERE id = ?", (user['id'],))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False

def import_guest_messages_to_conversation(user_id: int, guest_messages: list, title: str = None) -> int:
    if not guest_messages:
        return None
    if not title:
        title = "Imported Guest Session"
    conv_id = create_conversation(user_id, title)
    conn = get_db_connection()
    cursor = conn.cursor()
    for msg in guest_messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if content:
            cursor.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)", (conv_id, role, content))
    conn.commit()
    conn.close()
    return conv_id

