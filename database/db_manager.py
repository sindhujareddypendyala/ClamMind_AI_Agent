import json
import secrets
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy import or_, func

from database.session import engine, SessionLocal, Base
from database.models import (
    User,
    ChatSession,
    Message,
    Mood,
    Plan,
    Favorite,
    ConversationState,
    RefreshToken,
)


def init_db():
    """Creates tables if they do not exist (Alembic handles versioned schema migrations)."""
    Base.metadata.create_all(bind=engine)


# ==========================================
# User Operations
# ==========================================
def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    if not user_id:
        return None
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        return user.to_dict() if user else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    if not email:
        return None
    clean_email = email.strip().lower()
    with SessionLocal() as db:
        user = db.query(User).filter(func.lower(User.email) == clean_email).first()
        return user.to_dict() if user else None


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    with SessionLocal() as db:
        user = db.query(User).filter(User.session_token == token.strip()).first()
        return user.to_dict() if user else None


def create_user(name: str, age: int, occupation: str, session_token: str = None) -> int:
    if not session_token:
        session_token = secrets.token_hex(24)
    with SessionLocal() as db:
        user = User(
            name=name.strip(),
            age=age,
            occupation=occupation.strip() if occupation else "",
            session_token=session_token,
            role="user",
            is_guest=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id


def create_auth_user(
    email: str,
    password_hash: str,
    name: str = "",
    age: Optional[int] = 20,
    occupation: str = "",
    role: str = "user",
    verification_token: Optional[str] = None,
) -> int:
    clean_email = email.strip().lower()
    display_name = name.strip() if name and name.strip() else clean_email.split("@")[0]
    session_token = secrets.token_hex(24)
    with SessionLocal() as db:
        user = User(
            email=clean_email,
            password_hash=password_hash,
            name=display_name,
            age=age,
            occupation=occupation.strip() if occupation else "",
            role=role,
            is_guest=False,
            session_token=session_token,
            verification_token=verification_token,
            is_verified=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id


def create_guest_user(name: str = "Guest") -> int:
    """Creates an isolated temporary guest account expiring in 24 hours."""
    purge_expired_guest_users()
    session_token = secrets.token_hex(24)
    expires_at = datetime.utcnow() + timedelta(hours=24)
    unique_suffix = secrets.token_hex(6)
    with SessionLocal() as db:
        user = User(
            name=name,
            age=None,
            occupation="",
            email=f"guest_{unique_suffix}@guest.local",
            password_hash=None,
            role="guest",
            is_guest=True,
            guest_expires_at=expires_at,
            session_token=session_token,
            is_verified=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id


def purge_expired_guest_users() -> int:
    """Deletes expired temporary guest accounts and cascades all their associated data."""
    now = datetime.utcnow()
    with SessionLocal() as db:
        expired = (
            db.query(User)
            .filter(User.is_guest.is_(True), User.guest_expires_at < now)
            .all()
        )
        count = len(expired)
        for u in expired:
            db.delete(u)
        if count:
            db.commit()
        return count


def update_user(user_id: int, name: str, age: Optional[int], occupation: str):
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.name = name
            user.age = age
            user.occupation = occupation
            db.commit()


def update_user_password(user_id: int, password_hash: str):
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.password_hash = password_hash
            db.commit()


def delete_user_profile(user_id: int):
    """Cascades deletion across all user records (sessions, messages, moods, plans, favorites, tokens)."""
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            db.delete(user)
            db.commit()


# ==========================================
# Refresh Tokens & Verification / Reset
# ==========================================
def store_refresh_token(user_id: int, token: str, expires_at: datetime, family_id: Optional[str] = None):
    from utils.security import hash_token, generate_secure_token
    token_digest = hash_token(token)
    fam = family_id or generate_secure_token(16)
    with SessionLocal() as db:
        rt = RefreshToken(
            user_id=user_id,
            token=token_digest,
            family_id=fam,
            expires_at=expires_at,
            revoked=0,
        )
        db.add(rt)
        db.commit()
    return fam


def get_refresh_token_record(token: str) -> Optional[Dict[str, Any]]:
    """Looks up a refresh token by its SHA-256 hash (including revoked records for reuse detection)."""
    if not token:
        return None
    from utils.security import hash_token
    token_digest = hash_token(token)
    with SessionLocal() as db:
        rt = db.query(RefreshToken).filter(RefreshToken.token == token_digest).first()
        return rt.to_dict() if rt else None


def get_valid_refresh_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    from utils.security import hash_token
    token_digest = hash_token(token)
    now = datetime.utcnow()
    with SessionLocal() as db:
        rt = (
            db.query(RefreshToken)
            .filter(
                RefreshToken.token == token_digest,
                RefreshToken.revoked == 0,
                RefreshToken.expires_at > now,
            )
            .first()
        )
        return rt.to_dict() if rt else None


def revoke_refresh_token(token: str):
    from utils.security import hash_token
    token_digest = hash_token(token)
    with SessionLocal() as db:
        rt = db.query(RefreshToken).filter(RefreshToken.token == token_digest).first()
        if rt:
            rt.revoked = 1
            db.commit()


def revoke_refresh_token_family(family_id: Optional[str], user_id: Optional[int] = None):
    """Revokes all refresh tokens belonging to a compromised token family (and user fallback)."""
    with SessionLocal() as db:
        if family_id:
            db.query(RefreshToken).filter(RefreshToken.family_id == family_id).update(
                {"revoked": 1}
            )
        elif user_id:
            db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update(
                {"revoked": 1}
            )
        db.commit()


def revoke_all_user_refresh_tokens(user_id: int):
    with SessionLocal() as db:
        db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update(
            {"revoked": 1}
        )
        db.commit()


def set_reset_token(user_id: int, reset_token: str, expires_at: datetime):
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.reset_token = reset_token
            user.reset_token_expires = expires_at
            db.commit()


def get_user_by_reset_token(reset_token: str) -> Optional[Dict[str, Any]]:
    if not reset_token:
        return None
    now = datetime.utcnow()
    with SessionLocal() as db:
        user = (
            db.query(User)
            .filter(User.reset_token == reset_token, User.reset_token_expires > now)
            .first()
        )
        return user.to_dict() if user else None


def clear_reset_token(user_id: int):
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.reset_token = None
            user.reset_token_expires = None
            db.commit()


def verify_user_email(token: str) -> bool:
    if not token:
        return False
    with SessionLocal() as db:
        user = db.query(User).filter(User.verification_token == token).first()
        if user:
            user.is_verified = True
            user.verification_token = None
            db.commit()
            return True
        return False


# ==========================================
# Chat Sessions & Messages
# ==========================================
def create_conversation(user_id: int, title: str) -> int:
    with SessionLocal() as db:
        cs = ChatSession(user_id=user_id, title=title[:200])
        db.add(cs)
        db.commit()
        db.refresh(cs)
        return cs.id


def get_conversations(user_id: int, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    with SessionLocal() as db:
        rows = (
            db.query(ChatSession)
            .filter(ChatSession.user_id == user_id)
            .order_by(ChatSession.pinned.desc(), ChatSession.created_at.desc(), ChatSession.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return [r.to_dict() for r in rows]


def count_conversations(user_id: int) -> int:
    with SessionLocal() as db:
        return db.query(ChatSession).filter(ChatSession.user_id == user_id).count()


def get_conversation(conversation_id: int) -> Optional[Dict[str, Any]]:
    with SessionLocal() as db:
        row = db.query(ChatSession).filter(ChatSession.id == conversation_id).first()
        return row.to_dict() if row else None


def delete_conversation(conversation_id: int):
    with SessionLocal() as db:
        row = db.query(ChatSession).filter(ChatSession.id == conversation_id).first()
        if row:
            db.delete(row)
            db.commit()


def rename_conversation(conversation_id: int, new_title: str):
    with SessionLocal() as db:
        row = db.query(ChatSession).filter(ChatSession.id == conversation_id).first()
        if row:
            row.title = new_title[:200]
            db.commit()


def toggle_pin_conversation(conversation_id: int) -> bool:
    with SessionLocal() as db:
        row = db.query(ChatSession).filter(ChatSession.id == conversation_id).first()
        if not row:
            return False
        row.pinned = 1 if row.pinned == 0 else 0
        db.commit()
        return row.pinned == 1


def get_conversation_messages(conversation_id: int, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    with SessionLocal() as db:
        q = (
            db.query(Message)
            .filter(Message.session_id == conversation_id)
            .order_by(Message.id.asc())
        )
        rows = q.all()
        if limit and len(rows) > limit:
            rows = rows[-limit:]
        return [r.to_dict() for r in rows]


def add_message(conversation_id: int, role: str, content: str, emotion: Optional[str] = None) -> int:
    with SessionLocal() as db:
        msg = Message(
            session_id=conversation_id,
            role=role,
            content=content,
            emotion=emotion,
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg.id


# ==========================================
# Mood Operations
# ==========================================
def log_mood(
    user_id: int,
    mood: str,
    stress_level: int,
    anxiety_level: int,
    energy_level: int,
    sleep_hours: float,
    trigger: str,
    notes: str,
) -> int:
    with SessionLocal() as db:
        entry = Mood(
            user_id=user_id,
            mood=mood,
            stress_level=stress_level,
            anxiety_level=anxiety_level,
            energy_level=energy_level,
            sleep_hours=sleep_hours,
            trigger=trigger,
            notes=notes,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry.id


def log_auto_mood(user_id: int, conversation_id: int, emotion: str, wellness_score: int) -> int:
    with SessionLocal() as db:
        entry = Mood(
            user_id=user_id,
            session_id=conversation_id,
            emotion=emotion,
            mood=emotion,
            wellness_score=wellness_score,
            stress_level=0,
            anxiety_level=0,
            energy_level=0,
            sleep_hours=0.0,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry.id


def get_mood_logs(user_id: int, days: int = 30) -> List[Dict[str, Any]]:
    with SessionLocal() as db:
        rows = (
            db.query(Mood)
            .filter(Mood.user_id == user_id)
            .order_by(Mood.created_at.desc(), Mood.id.desc())
            .limit(days)
            .all()
        )
        logs = [r.to_dict() for r in rows]
        logs.reverse()
        return logs


def count_sleep_mention_sessions(user_id: int) -> int:
    with SessionLocal() as db:
        return (
            db.query(func.count(func.distinct(Message.session_id)))
            .join(ChatSession, Message.session_id == ChatSession.id)
            .filter(
                ChatSession.user_id == user_id,
                or_(
                    Message.content.ilike("%sleep%"),
                    Message.content.ilike("%insomnia%"),
                    Message.content.ilike("%tired%"),
                    Message.content.ilike("%wake up%"),
                ),
            )
            .scalar()
            or 0
        )


# ==========================================
# Wellness Plans
# ==========================================
def create_wellness_plan(user_id: int, plan_type: str, title: str, description: str, tasks: list) -> int:
    tasks_json = json.dumps(tasks)
    with SessionLocal() as db:
        plan = Plan(
            user_id=user_id,
            type=plan_type,
            title=title,
            description=description,
            tasks_json=tasks_json,
            progress=0.0,
            completed=0,
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        return plan.id


def get_wellness_plans(user_id: int) -> List[Dict[str, Any]]:
    with SessionLocal() as db:
        rows = (
            db.query(Plan)
            .filter(Plan.user_id == user_id)
            .order_by(Plan.created_at.desc(), Plan.id.desc())
            .all()
        )
        return [r.to_dict() for r in rows]


def get_wellness_plan(plan_id: int) -> Optional[Dict[str, Any]]:
    with SessionLocal() as db:
        row = db.query(Plan).filter(Plan.id == plan_id).first()
        return row.to_dict() if row else None


def update_wellness_plan(plan_id: int, tasks: list, progress: float, completed: int):
    tasks_json = json.dumps(tasks)
    with SessionLocal() as db:
        row = db.query(Plan).filter(Plan.id == plan_id).first()
        if row:
            row.tasks_json = tasks_json
            row.progress = progress
            row.completed = completed
            db.commit()


def delete_wellness_plan(plan_id: int):
    with SessionLocal() as db:
        row = db.query(Plan).filter(Plan.id == plan_id).first()
        if row:
            db.delete(row)
            db.commit()


# ==========================================
# Favorites
# ==========================================
def add_favorite(user_id: int, fav_type: str, content: str) -> int:
    with SessionLocal() as db:
        fav = Favorite(user_id=user_id, type=fav_type, content=content)
        db.add(fav)
        db.commit()
        db.refresh(fav)
        return fav.id


def get_favorites(user_id: int) -> List[Dict[str, Any]]:
    with SessionLocal() as db:
        rows = (
            db.query(Favorite)
            .filter(Favorite.user_id == user_id)
            .order_by(Favorite.saved_at.desc(), Favorite.id.desc())
            .all()
        )
        return [r.to_dict() for r in rows]


def get_favorite(fav_id: int) -> Optional[Dict[str, Any]]:
    with SessionLocal() as db:
        row = db.query(Favorite).filter(Favorite.id == fav_id).first()
        return row.to_dict() if row else None


def delete_favorite(fav_id: int):
    with SessionLocal() as db:
        row = db.query(Favorite).filter(Favorite.id == fav_id).first()
        if row:
            db.delete(row)
            db.commit()


# ==========================================
# Export Data
# ==========================================
def export_user_data(user_id: int) -> Optional[Dict[str, Any]]:
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return None

        profile = user.to_dict()
        # Strip sensitive credential fields from export
        profile.pop("password_hash", None)
        profile.pop("reset_token", None)
        profile.pop("verification_token", None)

        data = {
            "profile": profile,
            "conversations": [],
            "mood_logs": [],
            "wellness_plans": [],
            "favorites": [],
        }

        convs = (
            db.query(ChatSession)
            .filter(ChatSession.user_id == user_id)
            .order_by(ChatSession.created_at.asc())
            .all()
        )
        for conv in convs:
            conv_dict = conv.to_dict()
            msgs = (
                db.query(Message)
                .filter(Message.session_id == conv.id)
                .order_by(Message.id.asc())
                .all()
            )
            conv_dict["messages"] = [m.to_dict() for m in msgs]
            data["conversations"].append(conv_dict)

        moods = (
            db.query(Mood)
            .filter(Mood.user_id == user_id)
            .order_by(Mood.created_at.asc())
            .all()
        )
        data["mood_logs"] = [m.to_dict() for m in moods]

        plans = db.query(Plan).filter(Plan.user_id == user_id).all()
        data["wellness_plans"] = [p.to_dict() for p in plans]

        favs = db.query(Favorite).filter(Favorite.user_id == user_id).all()
        data["favorites"] = [f.to_dict() for f in favs]

        return data


# ==========================================
# Conversation States
# ==========================================
def get_conversation_state(conversation_id: int) -> Optional[Dict[str, Any]]:
    with SessionLocal() as db:
        row = (
            db.query(ConversationState)
            .filter(ConversationState.session_id == conversation_id)
            .first()
        )
        return row.to_dict() if row else None


def save_conversation_state(
    conversation_id: int,
    current_topic: str,
    current_emotion: str,
    conversation_stage: int,
):
    with SessionLocal() as db:
        row = (
            db.query(ConversationState)
            .filter(ConversationState.session_id == conversation_id)
            .first()
        )
        if row:
            row.current_topic = current_topic
            row.current_emotion = current_emotion
            row.conversation_stage = conversation_stage
            row.updated_at = datetime.utcnow()
        else:
            row = ConversationState(
                session_id=conversation_id,
                current_topic=current_topic,
                current_emotion=current_emotion,
                conversation_stage=conversation_stage,
            )
            db.add(row)
        db.commit()


def get_intake_state(conversation_id: Optional[int]) -> Dict[str, Any]:
    """Loads persisted structured intake facts and stage for a session."""
    empty = {
        "cause": None,
        "duration": None,
        "intensity": None,
        "impact": None,
        "tried": None,
        "stage": "listen",
        "questions_asked": 0,
    }
    if not conversation_id:
        return empty
    with SessionLocal() as db:
        row = (
            db.query(ConversationState)
            .filter(ConversationState.session_id == conversation_id)
            .first()
        )
        if not row:
            return empty
        return {
            "cause": row.intake_cause,
            "duration": row.intake_duration,
            "intensity": row.intake_intensity,
            "impact": row.intake_impact,
            "tried": row.intake_tried,
            "stage": row.intake_stage or "listen",
            "questions_asked": int(row.questions_asked or 0),
        }


def save_intake_state(conversation_id: int, intake_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Persists merged intake facts into conversation_states.
    NEVER overwrites an already-known non-null fact with null.
    """
    if not conversation_id:
        return intake_data

    with SessionLocal() as db:
        row = (
            db.query(ConversationState)
            .filter(ConversationState.session_id == conversation_id)
            .first()
        )
        if not row:
            row = ConversationState(session_id=conversation_id)
            db.add(row)

        if intake_data.get("cause") is not None:
            row.intake_cause = str(intake_data["cause"])[:250]
            row.current_topic = str(intake_data["cause"])[:150]
        if intake_data.get("duration") is not None:
            row.intake_duration = str(intake_data["duration"])[:120]
        if intake_data.get("intensity") is not None:
            row.intake_intensity = int(intake_data["intensity"])
        if intake_data.get("impact") is not None:
            row.intake_impact = str(intake_data["impact"])[:250]
        if intake_data.get("tried") is not None:
            row.intake_tried = str(intake_data["tried"])[:250]
        if intake_data.get("emotion"):
            row.current_emotion = str(intake_data["emotion"])[:50]
        if intake_data.get("stage"):
            row.intake_stage = str(intake_data["stage"])[:20]
        if intake_data.get("questions_asked") is not None:
            row.questions_asked = int(intake_data["questions_asked"])
        row.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(row)
        return {
            "cause": row.intake_cause,
            "duration": row.intake_duration,
            "intensity": row.intake_intensity,
            "impact": row.intake_impact,
            "tried": row.intake_tried,
            "stage": row.intake_stage,
            "questions_asked": int(row.questions_asked or 0),
        }


def import_guest_messages_to_conversation(user_id: int, guest_messages: list, title: str = None) -> Optional[int]:
    if not guest_messages:
        return None
    conv_id = create_conversation(user_id, title or "Imported Guest Session")
    with SessionLocal() as db:
        for msg in guest_messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if content:
                db.add(Message(session_id=conv_id, role=role, content=content))
        db.commit()
    return conv_id
