"""
User authentication and route protection dependencies for CalmMind AI.
Every protected API route enforces verified JWT authentication via require_user / get_current_user_id.
"""

from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import Header, HTTPException, Depends, Request
import database.db_manager as db
from utils.security import decode_access_token


def require_user(
    request: Request,
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> Dict[str, Any]:
    """
    Validates a Bearer JWT access token and returns the authenticated user dict.
    Rejects unauthenticated, expired, tampered, or expired-guest requests with 401.
    """
    token = None
    if authorization and authorization.strip().startswith("Bearer "):
        token = authorization.strip().split(" ", 1)[1].strip()
    elif request and request.cookies.get("access_token"):
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please log in.",
        )

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token.",
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Malformed token subject.")

    user = db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User account not found.")

    # Reject and purge expired temporary guest accounts
    if user.get("is_guest") and user.get("guest_expires_at"):
        try:
            exp_dt = datetime.strptime(user["guest_expires_at"], "%Y-%m-%d %H:%M:%S")
            if exp_dt < datetime.utcnow():
                db.delete_user_profile(user_id)
                raise HTTPException(status_code=401, detail="Demo session expired. Please start a new session or sign up.")
        except ValueError:
            pass

    return {
        "id": user["id"],
        "user": user,
        "role": user.get("role", "user"),
        "is_guest": bool(user.get("is_guest", False)),
        "email": user.get("email"),
        "name": user.get("name"),
    }


def get_current_user_id(current_user: Dict[str, Any] = Depends(require_user)) -> int:
    """Returns the verified integer user_id of the authenticated caller."""
    return current_user["id"]
