from fastapi import APIRouter, HTTPException, Depends, Header, Response, Request
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import re

import database.db_manager as db
from utils.auth import get_current_user_optional, require_user, get_current_user_id
from utils.security import (
    get_password_hash,
    verify_password,
    validate_password_strength,
    create_access_token,
    generate_secure_token,
    REFRESH_TOKEN_EXPIRE_DAYS
)
from utils.limiter import limiter
from services.guest_session_manager import guest_store

router = APIRouter()

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# Schemas
class SignupSchema(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    name: Optional[str] = Field("", max_length=100)
    age: Optional[int] = Field(20, ge=1, le=120)
    occupation: Optional[str] = Field("", max_length=100)

class LoginSchema(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)

class RefreshSchema(BaseModel):
    refresh_token: Optional[str] = Field(None, max_length=256)

class ForgotPasswordSchema(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)

class ResetPasswordSchema(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)

class ImportGuestChatSchema(BaseModel):
    guest_session_id: str = Field(..., min_length=1, max_length=100)
    title: Optional[str] = Field(None, max_length=200)

class ProfileSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(20, ge=1, le=120)
    occupation: str = Field("", max_length=100)


def _safe_user_dict(user: dict) -> dict:
    return {
        "id": user["id"],
        "email": user.get("email"),
        "name": user.get("name"),
        "age": user.get("age"),
        "occupation": user.get("occupation"),
        "role": user.get("role", "user"),
        "is_verified": bool(user.get("is_verified", 0)),
        "session_token": user.get("session_token")
    }


# Auth Endpoints
@router.post("/signup")
def signup(data: SignupSchema, response: Response):
    clean_email = data.email.strip().lower()
    if not re.match(EMAIL_REGEX, clean_email):
        raise HTTPException(status_code=400, detail="Invalid email format.")

    # Validate password complexity
    is_valid_pw, pw_error = validate_password_strength(data.password)
    if not is_valid_pw:
        raise HTTPException(status_code=400, detail=pw_error)

    # Check if user already exists
    existing = db.get_user_by_email(clean_email)
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    password_hash = get_password_hash(data.password)
    verif_token = generate_secure_token(24)

    user_id = db.create_auth_user(
        email=clean_email,
        password_hash=password_hash,
        name=data.name.strip() if data.name else "",
        age=data.age or 20,
        occupation=data.occupation.strip() if data.occupation else "",
        role="user",
        verification_token=verif_token
    )

    created_user = db.get_user_by_id(user_id)

    # Issue tokens
    access_token = create_access_token({"sub": str(user_id), "email": clean_email, "role": "user"})
    refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    db.store_refresh_token(user_id, refresh_token, refresh_exp)

    # Set httpOnly Secure refresh cookie (SameSite=none for cross-domain support)
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    )

    return {
        "status": "success",
        "message": "Account created successfully.",
        "access_token": access_token,
        "token_type": "bearer",
        "refresh_token": refresh_token,
        "user": _safe_user_dict(created_user),
        "verification_token": verif_token
    }


@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, data: LoginSchema, response: Response):
    clean_email = data.email.strip().lower()
    user = db.get_user_by_email(clean_email)

    # Brute-force protection: generic error message
    if not user or not user.get("password_hash") or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user_id = user["id"]
    access_token = create_access_token({"sub": str(user_id), "email": clean_email, "role": user.get("role", "user")})
    refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    db.store_refresh_token(user_id, refresh_token, refresh_exp)

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    )

    return {
        "status": "success",
        "message": "Logged in successfully.",
        "access_token": access_token,
        "token_type": "bearer",
        "refresh_token": refresh_token,
        "user": _safe_user_dict(user)
    }


@router.post("/refresh")
def refresh_token_endpoint(request: Request, response: Response, body: Optional[RefreshSchema] = None):
    token = None
    if request.cookies.get("refresh_token"):
        token = request.cookies.get("refresh_token")
    elif body and body.refresh_token:
        token = body.refresh_token.strip()

    if not token:
        raise HTTPException(status_code=401, detail="Refresh token required.")

    token_record = db.get_valid_refresh_token(token)
    if not token_record:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    # Refresh token rotation: revoke used token
    db.revoke_refresh_token(token)

    user = db.get_user_by_id(token_record["user_id"])
    if not user:
        raise HTTPException(status_code=401, detail="User account not found.")

    new_refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    db.store_refresh_token(user["id"], new_refresh_token, refresh_exp)

    new_access_token = create_access_token({"sub": str(user["id"]), "email": user.get("email"), "role": user.get("role", "user")})

    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    )

    return {
        "status": "success",
        "access_token": new_access_token,
        "token_type": "bearer",
        "refresh_token": new_refresh_token,
        "user": _safe_user_dict(user)
    }


@router.post("/logout")
def logout(request: Request, response: Response, body: Optional[RefreshSchema] = None):
    token = request.cookies.get("refresh_token") or (body.refresh_token if body else None)
    if token:
        db.revoke_refresh_token(token)

    response.delete_cookie(key="refresh_token")
    return {"status": "success", "message": "Logged out successfully."}


@router.get("/me")
def get_current_user_profile(current_user: dict = Depends(require_user)):
    user = db.get_user_by_id(current_user["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return {
        "status": "success",
        "user": _safe_user_dict(user)
    }


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(request: Request, data: ForgotPasswordSchema):
    clean_email = data.email.strip().lower()
    user = db.get_user_by_email(clean_email)
    reset_token = None

    if user:
        reset_token = generate_secure_token(32)
        exp = datetime.utcnow() + timedelta(hours=1)
        db.set_reset_token(user["id"], reset_token, exp)

    return {
        "status": "success",
        "message": "If an account exists with this email, password reset instructions have been generated.",
        "reset_token": reset_token
    }


@router.post("/reset-password")
@limiter.limit("5/minute")
def reset_password(request: Request, data: ResetPasswordSchema):
    is_valid_pw, pw_error = validate_password_strength(data.new_password)
    if not is_valid_pw:
        raise HTTPException(status_code=400, detail=pw_error)

    user = db.get_user_by_reset_token(data.token.strip())
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user_id = user["id"]
    new_hash = get_password_hash(data.new_password)
    db.update_user_password(user_id, new_hash)
    db.clear_reset_token(user_id)
    db.revoke_all_user_refresh_tokens(user_id)

    return {
        "status": "success",
        "message": "Password has been successfully reset. Please log in with your new password."
    }


@router.get("/verify-email")
def verify_email(token: str):
    if not token or not token.strip():
        raise HTTPException(status_code=400, detail="Verification token is required.")

    success = db.verify_user_email(token.strip())
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token.")

    return {"status": "success", "message": "Email has been successfully verified."}


@router.post("/import-guest-chat")
def import_guest_chat(data: ImportGuestChatSchema, current_user: dict = Depends(require_user)):
    user_id = current_user["id"]
    guest_messages = guest_store.get_messages(data.guest_session_id)
    if not guest_messages:
        return {"status": "success", "message": "No guest messages found to import.", "conversation_id": None}

    conv_id = db.import_guest_messages_to_conversation(user_id, guest_messages, data.title)
    guest_store.clear(data.guest_session_id)

    return {
        "status": "success",
        "message": f"Successfully imported {len(guest_messages)} messages into your account.",
        "conversation_id": conv_id,
        "messages_imported": len(guest_messages)
    }


# Backwards Compatible Profile & Privacy Endpoints
@router.get("/profile")
def get_profile(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token"),
    user_info: dict = Depends(get_current_user_optional)
):
    if not user_info.get("is_guest") and user_info.get("id"):
        user = db.get_user_by_id(user_info["id"])
        if user:
            return {"logged_in": True, "user": _safe_user_dict(user)}

    # Fallback to legacy checks
    user = None
    if x_session_token and x_session_token.strip():
        user = db.get_user_by_token(x_session_token.strip())
    if not user and x_user_id and x_user_id.strip():
        try:
            user = db.get_user_by_id(int(x_user_id.strip()))
        except ValueError:
            pass

    if not user:
        return {"logged_in": False, "user": None}
    return {"logged_in": True, "user": _safe_user_dict(user)}


@router.post("/profile")
def save_profile(
    profile: ProfileSchema,
    user_info: dict = Depends(get_current_user_optional)
):
    if not profile.name.strip():
        raise HTTPException(status_code=400, detail="Name cannot be empty.")

    if not user_info.get("is_guest") and user_info.get("id"):
        user_id = user_info["id"]
        db.update_user(user_id, profile.name.strip(), profile.age, profile.occupation.strip())
    else:
        user_id = db.create_user(profile.name.strip(), profile.age, profile.occupation.strip())

    updated_user = db.get_user_by_id(user_id)
    return {
        "status": "success",
        "message": "Profile saved successfully.",
        "user": _safe_user_dict(updated_user),
        "session_token": updated_user.get("session_token")
    }


@router.delete("/profile/{user_id}")
def delete_profile(user_id: int, current_user_id: int = Depends(get_current_user_id)):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this profile.")

    existing_user = db.get_user_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    db.delete_user_profile(user_id)
    return {"status": "success", "message": "Profile and all associated data deleted."}


@router.delete("/my-data")
def delete_my_data(current_user_id: int = Depends(get_current_user_id)):
    """Permanent deletion of all data associated with the authenticated user."""
    db.delete_user_profile(current_user_id)
    return {
        "status": "success",
        "message": "All your profile records, conversations, mood logs, and plans have been permanently erased."
    }


@router.get("/export/{user_id}")
def export_data(user_id: int, current_user_id: int = Depends(get_current_user_id)):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this data.")

    existing_user = db.get_user_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    data = db.export_user_data(user_id)
    if not data:
        raise HTTPException(status_code=404, detail="No data available to export.")
    return data


@router.get("/privacy-notice")
def get_privacy_notice():
    """Returns the CalmMind AI privacy notice explaining data retention and user rights."""
    return {
        "title": "CalmMind AI Privacy Policy & Notice",
        "scope": "Personal wellness and conversational mindfulness companion",
        "data_collected": [
            "User Profile: Chosen display name, email, age, and occupation",
            "Conversations: Dialogue transcripts for contextual companion memory (registered users only; guests are stored transiently in memory)",
            "Mood Logs: Self-reported stress, anxiety, energy, and sleep metrics",
            "Wellness Plans: Micro-goals and habit tracking progress",
            "Bookmarked Guidance: Saved companion insights and exercises"
        ],
        "data_storage": "Stored securely in your private session database partition.",
        "third_party_sharing": "Zero third-party monetization or ad tracking. Anonymized dialogue queries are sent securely to Groq inference API.",
        "user_control": "You may export your complete data or trigger a permanent 'Delete All My Data' purge at any time."
    }
