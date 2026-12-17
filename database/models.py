from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import relationship
from database.session import Base


def _fmt_dt(dt: datetime | None) -> str | None:
    if not dt:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    age = Column(Integer, nullable=True)
    occupation = Column(String(100), nullable=True)
    email = Column(String(150), unique=True, index=True, nullable=True)
    password_hash = Column(String(255), nullable=True)
    role = Column(String(30), default="user", nullable=False)
    is_guest = Column(Boolean, default=False, nullable=False, index=True)
    guest_expires_at = Column(DateTime, nullable=True)
    session_token = Column(String(128), index=True, nullable=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_token = Column(String(255), nullable=True)
    reset_token = Column(String(255), nullable=True)
    reset_token_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    chat_sessions = relationship(
        "ChatSession", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    moods = relationship(
        "Mood", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    plans = relationship(
        "Plan", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    favorites = relationship(
        "Favorite", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    refresh_tokens = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "age": self.age,
            "occupation": self.occupation,
            "email": self.email,
            "password_hash": self.password_hash,
            "role": self.role,
            "is_guest": bool(self.is_guest),
            "guest_expires_at": _fmt_dt(self.guest_expires_at),
            "session_token": self.session_token,
            "is_verified": bool(self.is_verified),
            "verification_token": self.verification_token,
            "reset_token": self.reset_token,
            "reset_token_expires": _fmt_dt(self.reset_token_expires),
            "created_at": _fmt_dt(self.created_at),
        }


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    pinned = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="chat_sessions")
    messages = relationship(
        "Message", back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )
    state = relationship(
        "ConversationState",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "pinned": self.pinned,
            "created_at": _fmt_dt(self.created_at),
        }


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = Column(String(30), nullable=False)
    content = Column(Text, nullable=False)
    emotion = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    session = relationship("ChatSession", back_populates="messages")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "conversation_id": self.session_id,
            "role": self.role,
            "content": self.content,
            "emotion": self.emotion,
            "created_at": _fmt_dt(self.created_at),
        }


class Mood(Base):
    __tablename__ = "moods"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mood = Column(String(50), nullable=False)
    stress_level = Column(Integer, nullable=False, default=0)
    anxiety_level = Column(Integer, nullable=False, default=0)
    energy_level = Column(Integer, nullable=False, default=0)
    sleep_hours = Column(Float, nullable=False, default=0.0)
    trigger = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    session_id = Column(
        Integer, ForeignKey("chat_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    emotion = Column(String(50), nullable=True)
    wellness_score = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="moods")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "mood": self.mood,
            "stress_level": self.stress_level,
            "anxiety_level": self.anxiety_level,
            "energy_level": self.energy_level,
            "sleep_hours": self.sleep_hours,
            "trigger": self.trigger,
            "notes": self.notes,
            "session_id": self.session_id,
            "conversation_id": self.session_id,
            "emotion": self.emotion,
            "wellness_score": self.wellness_score,
            "created_at": _fmt_dt(self.created_at),
        }


class Plan(Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(100), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    tasks_json = Column(Text, nullable=False)
    progress = Column(Float, default=0.0, nullable=False)
    completed = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="plans")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "tasks_json": self.tasks_json,
            "progress": self.progress,
            "completed": self.completed,
            "created_at": _fmt_dt(self.created_at),
        }


class Favorite(Base):
    __tablename__ = "favorites"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(50), nullable=False)
    content = Column(Text, nullable=False)
    saved_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="favorites")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "type": self.type,
            "content": self.content,
            "saved_at": _fmt_dt(self.saved_at),
        }


class ConversationState(Base):
    __tablename__ = "conversation_states"

    session_id = Column(
        Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    current_topic = Column(String(150), nullable=True)
    current_emotion = Column(String(50), nullable=True)
    conversation_stage = Column(Integer, default=1, nullable=False)
    intake_cause = Column(String(250), nullable=True)
    intake_duration = Column(String(120), nullable=True)
    intake_intensity = Column(Integer, nullable=True)
    intake_impact = Column(String(250), nullable=True)
    intake_tried = Column(String(250), nullable=True)
    intake_stage = Column(String(20), default="listen", nullable=False)
    questions_asked = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    session = relationship("ChatSession", back_populates="state")

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "conversation_id": self.session_id,
            "current_topic": self.current_topic,
            "current_emotion": self.current_emotion,
            "conversation_stage": self.conversation_stage,
            "intake_cause": self.intake_cause,
            "intake_duration": self.intake_duration,
            "intake_intensity": self.intake_intensity,
            "intake_impact": self.intake_impact,
            "intake_tried": self.intake_tried,
            "intake_stage": self.intake_stage,
            "questions_asked": self.questions_asked,
            "updated_at": _fmt_dt(self.updated_at),
        }


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(255), unique=True, index=True, nullable=False)  # SHA-256 hash
    family_id = Column(String(64), index=True, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="refresh_tokens")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "token": self.token,
            "family_id": self.family_id,
            "expires_at": _fmt_dt(self.expires_at),
            "revoked": self.revoked,
            "created_at": _fmt_dt(self.created_at),
        }
