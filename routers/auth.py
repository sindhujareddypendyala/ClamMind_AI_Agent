import os
import re
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Response, Request
from pydantic import BaseModel, Field

import database.db_manager as db
from utils.auth import require_user, get_current_user_id
from utils.limiter import limiter, get_client_ip
from utils.logging_config import log_auth_event
from utils.security import (
    get_password_hash,
    verify_password,
    validate_password_strength,
    create_access_token,
    generate_secure_token,
    REFRESH_TOKEN_EXPIRE_DAYS,
)

router = APIRouter()

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _is_secure_cookie(request: Request) -> bool:
    """Use Secure cookies over HTTPS or in production."""
    if os.getenv("ENVIRONMENT", "").lower() == "production":
        return True
    if request.url.scheme == "https":
        return True
    if request.headers.get("x-forwarded-proto", "").lower() == "https":
        return True
    return False


def _set_refresh_cookie(response: Response, request: Request, refresh_token: str):
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=_is_secure_cookie(request),
        samesite="lax",
        path="/api/auth",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
    )


def _clear_refresh_cookie(response: Response, request: Request):
    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=_is_secure_cookie(request),
        samesite="lax",
        path="/api/auth",
    )


def _safe_user_dict(user: dict) -> dict:
    return {
        "id": user["id"],
        "email": user.get("email"),
        "name": user.get("name"),
        "age": user.get("age"),
        "occupation": user.get("occupation"),
        "role": user.get("role", "user"),
        "is_guest": bool(user.get("is_guest", False)),
        "is_verified": bool(user.get("is_verified", False)),
    }


# ==========================================
# Pydantic Request Schemas
# ==========================================
class RegisterSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: Optional[int] = Field(20, ge=1, le=120)
    occupation: Optional[str] = Field("", max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)


class LoginSchema(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordSchema(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)


class ResetPasswordSchema(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: Optional[int] = Field(20, ge=1, le=120)
    occupation: str = Field("", max_length=100)


# ==========================================
# Auth Endpoints
# ==========================================
@router.post("/register")
@router.post("/signup")
@limiter.limit("10/minute")
def register(request: Request, data: RegisterSchema, response: Response):
    clean_name = data.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Name cannot be empty.")

    clean_email = data.email.strip().lower()
    if not re.match(EMAIL_REGEX, clean_email):
        raise HTTPException(status_code=400, detail="Invalid email format.")

    is_valid_pw, pw_error = validate_password_strength(data.password)
    if not is_valid_pw:
        raise HTTPException(status_code=400, detail=pw_error)

    existing = db.get_user_by_email(clean_email)
    if existing:
        log_auth_event("register", status="error", error_type="duplicate_email")
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    password_hash = get_password_hash(data.password)
    verif_token = generate_secure_token(24)

    user_id = db.create_auth_user(
        email=clean_email,
        password_hash=password_hash,
        name=clean_name,
        age=data.age,
        occupation=data.occupation.strip() if data.occupation else "",
        role="user",
        verification_token=verif_token,
    )

    created_user = db.get_user_by_id(user_id)
    access_token = create_access_token({"sub": str(user_id), "role": "user"})
    refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    db.store_refresh_token(user_id, refresh_token, refresh_exp)

    _set_refresh_cookie(response, request, refresh_token)
    log_auth_event("register", user_id=user_id, status="ok")

    return {
        "status": "success",
        "message": "Account created successfully.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": _safe_user_dict(created_user),
    }


@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, data: LoginSchema, response: Response):
    clean_email = data.email.strip().lower()
    if not re.match(EMAIL_REGEX, clean_email):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user = db.get_user_by_email(clean_email)
    if (
        not user
        or user.get("is_guest")
        or not user.get("password_hash")
        or not verify_password(data.password, user["password_hash"])
    ):
        log_auth_event("login", status="error", error_type="invalid_credentials")
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user_id = user["id"]
    access_token = create_access_token({"sub": str(user_id), "role": user.get("role", "user")})
    refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    db.store_refresh_token(user_id, refresh_token, refresh_exp)

    _set_refresh_cookie(response, request, refresh_token)
    log_auth_event("login", user_id=user_id, status="ok")

    return {
        "status": "success",
        "message": "Logged in successfully.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": _safe_user_dict(user),
    }


@router.post("/demo")
@limiter.limit("10/minute", key_func=get_client_ip)
def create_demo_account(request: Request, response: Response):
    """
    Creates an isolated temporary guest account (is_guest=True, auto-purged after 24h)
    with its own scoped user_id and JWT/refresh cookie.
    """
    user_id = db.create_guest_user(name="Guest")
    user = db.get_user_by_id(user_id)

    access_token = create_access_token({"sub": str(user_id), "role": "guest"})
    refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + timedelta(hours=24)
    db.store_refresh_token(user_id, refresh_token, refresh_exp)

    _set_refresh_cookie(response, request, refresh_token)
    log_auth_event("demo_start", user_id=user_id, status="ok")

    return {
        "status": "success",
        "message": "Temporary demo session started (expires in 24 hours).",
        "access_token": access_token,
        "token_type": "bearer",
        "user": _safe_user_dict(user),
    }


@router.post("/refresh")
@limiter.limit("30/minute", key_func=get_client_ip)
def refresh_token_endpoint(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="Refresh token cookie required.")

    token_record = db.get_refresh_token_record(token)
    if not token_record:
        _clear_refresh_cookie(response, request)
        log_auth_event("refresh", status="error", error_type="invalid_refresh_token")
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    # Reuse detection: reusing a revoked token compromises the whole family chain
    if token_record.get("revoked"):
        db.revoke_refresh_token_family(token_record.get("family_id"), token_record.get("user_id"))
        _clear_refresh_cookie(response, request)
        log_auth_event(
            "refresh",
            user_id=token_record.get("user_id"),
            status="error",
            error_type="refresh_token_reuse_detected",
        )
        raise HTTPException(status_code=401, detail="Refresh token reuse detected. Please log in again.")

    # Expiry check
    if token_record.get("expires_at"):
        try:
            exp_dt = datetime.strptime(token_record["expires_at"], "%Y-%m-%d %H:%M:%S")
            if exp_dt <= datetime.utcnow():
                db.revoke_refresh_token(token)
                _clear_refresh_cookie(response, request)
                log_auth_event("refresh", user_id=token_record.get("user_id"), status="error", error_type="expired_refresh_token")
                raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
        except ValueError:
            pass

    user = db.get_user_by_id(token_record["user_id"])
    if not user:
        db.revoke_refresh_token(token)
        _clear_refresh_cookie(response, request)
        raise HTTPException(status_code=401, detail="User account not found.")

    if user.get("is_guest") and user.get("guest_expires_at"):
        try:
            exp_dt = datetime.strptime(user["guest_expires_at"], "%Y-%m-%d %H:%M:%S")
            if exp_dt < datetime.utcnow():
                db.delete_user_profile(user["id"])
                _clear_refresh_cookie(response, request)
                raise HTTPException(status_code=401, detail="Demo session expired.")
        except ValueError:
            pass

    # Rotate refresh token within the same family chain
    db.revoke_refresh_token(token)
    new_refresh_token = generate_secure_token(32)
    refresh_exp = datetime.utcnow() + (
        timedelta(hours=24) if user.get("is_guest") else timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.store_refresh_token(
        user["id"],
        new_refresh_token,
        refresh_exp,
        family_id=token_record.get("family_id"),
    )

    new_access_token = create_access_token({"sub": str(user["id"]), "role": user.get("role", "user")})
    _set_refresh_cookie(response, request, new_refresh_token)
    log_auth_event("refresh", user_id=user["id"], status="ok")

    return {
        "status": "success",
        "access_token": new_access_token,
        "token_type": "bearer",
        "user": _safe_user_dict(user),
    }


@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if token:
        rec = db.get_refresh_token_record(token)
        if rec:
            db.revoke_refresh_token_family(rec.get("family_id"), rec.get("user_id"))
        else:
            db.revoke_refresh_token(token)
    _clear_refresh_cookie(response, request)
    log_auth_event("logout", status="ok")
    return {"status": "success", "message": "Logged out successfully."}


@router.get("/me")
def get_current_user_profile(current_user: dict = Depends(require_user)):
    user = db.get_user_by_id(current_user["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return {
        "status": "success",
        "user": _safe_user_dict(user),
    }


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(request: Request, data: ForgotPasswordSchema):
    clean_email = data.email.strip().lower()
    user = db.get_user_by_email(clean_email)
    reset_token = None

    if user and not user.get("is_guest"):
        reset_token = generate_secure_token(32)
        exp = datetime.utcnow() + timedelta(hours=1)
        db.set_reset_token(user["id"], reset_token, exp)
        log_auth_event("forgot_password", user_id=user["id"], status="ok")

    payload = {
        "status": "success",
        "message": "If an account exists with this email, password reset instructions have been generated.",
    }
    if os.getenv("ENVIRONMENT", "").lower() != "production":
        payload["reset_token"] = reset_token
    return payload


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
    log_auth_event("reset_password", user_id=user_id, status="ok")

    return {
        "status": "success",
        "message": "Password has been successfully reset. Please log in with your new password.",
    }


@router.get("/verify-email")
def verify_email(token: str):
    if not token or not token.strip():
        raise HTTPException(status_code=400, detail="Verification token is required.")
    success = db.verify_user_email(token.strip())
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token.")
    return {"status": "success", "message": "Email has been successfully verified."}


# ==========================================
# Authenticated Profile, Export & Data Purge
# ==========================================
@router.get("/profile")
def get_profile(current_user: dict = Depends(require_user)):
    user = db.get_user_by_id(current_user["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return {"logged_in": True, "user": _safe_user_dict(user)}


@router.put("/profile")
@router.post("/profile")
def save_profile(profile: ProfileSchema, current_user: dict = Depends(require_user)):
    clean_name = profile.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Name cannot be empty.")

    user_id = current_user["id"]
    db.update_user(user_id, clean_name, profile.age, profile.occupation.strip())
    updated_user = db.get_user_by_id(user_id)
    log_auth_event("profile_update", user_id=user_id, status="ok")

    return {
        "status": "success",
        "message": "Profile updated successfully.",
        "user": _safe_user_dict(updated_user),
    }


@router.delete("/profile/{user_id}")
def delete_profile(
    user_id: int,
    request: Request,
    response: Response,
    current_user_id: int = Depends(get_current_user_id),
):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this profile.")

    existing_user = db.get_user_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    db.delete_user_profile(user_id)
    _clear_refresh_cookie(response, request)
    log_auth_event("account_delete", user_id=user_id, status="ok")
    return {"status": "success", "message": "Profile and all associated data deleted."}


@router.delete("/my-data")
def delete_my_data(
    request: Request,
    response: Response,
    current_user_id: int = Depends(get_current_user_id),
):
    """Cascading deletion of all data associated with the authenticated user."""
    db.delete_user_profile(current_user_id)
    _clear_refresh_cookie(response, request)
    log_auth_event("account_purge", user_id=current_user_id, status="ok")
    return {
        "status": "success",
        "message": "All your profile records, conversations, mood logs, and plans have been permanently erased.",
    }


@router.get("/export")
def export_my_data(current_user_id: int = Depends(get_current_user_id)):
    data = db.export_user_data(current_user_id)
    if not data:
        raise HTTPException(status_code=404, detail="No data available to export.")
    return data


@router.get("/export/{user_id}")
def export_data(user_id: int, current_user_id: int = Depends(get_current_user_id)):
    if current_user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this data.")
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
            "Conversations: Dialogue transcripts scoped strictly to your account",
            "Mood Logs: Self-reported stress, anxiety, energy, and sleep metrics",
            "Wellness Plans: Micro-goals and habit tracking progress",
            "Bookmarked Guidance: Saved companion insights and exercises",
        ],
        "data_storage": "Stored securely in your isolated account partition; temporary demo accounts auto-purge after 24 hours.",
        "third_party_sharing": "Zero third-party monetization or ad tracking.",
        "user_control": "You may export your complete data or trigger a permanent cascading account deletion at any time.",
    }
