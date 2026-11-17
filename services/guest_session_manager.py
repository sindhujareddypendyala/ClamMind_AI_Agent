import time
from typing import Dict, List, Optional

class GuestSession:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.messages: List[Dict[str, str]] = []
        self.last_active: float = time.time()
        self.conversation_state: Dict = {}

    def touch(self):
        self.last_active = time.time()

    def add_message(self, role: str, content: str):
        self.touch()
        self.messages.append({
            "id": len(self.messages) + 1,
            "role": role,
            "content": content,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        })
        # Keep last 20 messages in memory
        if len(self.messages) > 20:
            self.messages = self.messages[-20:]

    def get_messages(self) -> List[Dict]:
        self.touch()
        return list(self.messages)

    def get_context_history(self, limit: int = 6) -> str:
        self.touch()
        recent = self.messages[-limit:] if len(self.messages) > limit else self.messages
        context_lines = []
        for m in recent:
            role_label = "User" if m["role"] == "user" else "Companion"
            context_lines.append(f"{role_label}: {m['content']}")
        return "\n".join(context_lines)

class GuestSessionStore:
    def __init__(self, ttl_seconds: int = 7200):  # 2-hour TTL
        self.sessions: Dict[str, GuestSession] = {}
        self.ttl_seconds = ttl_seconds
        self._last_cleanup = time.time()

    def _maybe_cleanup(self):
        now = time.time()
        # Clean up at most once every 5 minutes
        if now - self._last_cleanup > 300:
            expired_keys = [
                sid for sid, sess in self.sessions.items()
                if now - sess.last_active > self.ttl_seconds
            ]
            for sid in expired_keys:
                del self.sessions[sid]
            self._last_cleanup = now

    def get_or_create(self, session_id: str) -> GuestSession:
        self._maybe_cleanup()
        if not session_id:
            import uuid
            session_id = str(uuid.uuid4())
        if session_id not in self.sessions:
            self.sessions[session_id] = GuestSession(session_id)
        return self.sessions[session_id]

    def get_messages(self, session_id: str) -> List[Dict]:
        self._maybe_cleanup()
        if session_id in self.sessions:
            return self.sessions[session_id].get_messages()
        return []

    def add_message(self, session_id: str, role: str, content: str):
        session = self.get_or_create(session_id)
        session.add_message(role, content)

    def get_context(self, session_id: str) -> str:
        if session_id in self.sessions:
            return self.sessions[session_id].get_context_history()
        return ""

    def clear(self, session_id: str):
        if session_id in self.sessions:
            del self.sessions[session_id]

guest_store = GuestSessionStore()
