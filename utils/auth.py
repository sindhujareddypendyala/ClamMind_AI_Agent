"""
User authentication and session verification utilities for CalmMind AI.
Provides dependencies for:
1. get_current_user_optional: Allows anonymous guests or authenticated users (chat routes).
2. require_user: Enforces strict authenticated user requirement (protected routes).
3. get_current_user_id: Convenience helper returning integer user ID for authenticated routes.
"""

from fastapi import Header, HTTPException, Depends, Request
from typing import Optional, Dict, Any
import uuid
import database.db_manager as db
from utils.security import decode_access_token

def get_current_user_optional(
    request: Request,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token"),
    x_guest_session_id: Optional[str] = Header(None, alias="X-Guest-Session-Id"),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
) -> Dict[str, Any]:
    """
    Identifies the requester as either an authenticated user or a guest.
    Checks:
    1. Bearer JWT in Authorization header or access_token cookie
    2. Session token in X-Session-Token
    3. Legacy X-User-Id header
    4. Falls back to Guest Mode with an anonymous UUID session ID.
    """
    token = None
    if authorization and authorization.strip().startswith("Bearer "):
        token = authorization.strip().split(" ", 1)[1].strip()
    elif request and request.cookies.get("access_token"):
        token = request.cookies.get("access_token")

    # If an explicit Bearer token is provided, it must be valid (not expired or tampered)
    if token:
        payload = decode_access_token(token)
        if not payload or "sub" not in payload:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired access token."
            )
        try:
            user_id = int(payload["sub"])
            user = db.get_user_by_id(user_id)
            if not user:
                raise HTTPException(status_code=401, detail="User account not found.")
            return {
                "id": user["id"],
                "user": user,
                "role": user.get("role", "user"),
                "is_guest": False,
                "email": user.get("email"),
                "name": user.get("name")
            }
        except ValueError:
            raise HTTPException(status_code=401, detail="Malformed token subject.")

    # Check X-Session-Token
    if x_session_token and x_session_token.strip():
        user = db.get_user_by_token(x_session_token.strip())
        if user:
            return {
                "id": user["id"],
                "user": user,
                "role": user.get("role", "user"),
                "is_guest": False,
                "email": user.get("email"),
                "name": user.get("name")
            }

    # Check legacy X-User-Id header (for backwards compatibility)
    if x_user_id and x_user_id.strip():
        try:
            uid = int(x_user_id.strip())
            user = db.get_user_by_id(uid)
            if user:
                return {
                    "id": user["id"],
                    "user": user,
                    "role": user.get("role", "user"),
                    "is_guest": False,
                    "email": user.get("email"),
                    "name": user.get("name")
                }
        except ValueError:
            pass

    # Requester is a Guest
    guest_sid = x_guest_session_id.strip() if x_guest_session_id and x_guest_session_id.strip() else None
    if not guest_sid and request and request.cookies.get("guest_session_id"):
        guest_sid = request.cookies.get("guest_session_id")
    if not guest_sid:
        guest_sid = str(uuid.uuid4())

    return {
        "id": None,
        "user": None,
        "role": "guest",
        "is_guest": True,
        "guest_session_id": guest_sid,
        "name": "Guest",
        "email": None
    }

def require_user(user: Dict[str, Any] = Depends(get_current_user_optional)) -> Dict[str, Any]:
    """
    Enforces authentication. Rejects guest visitors with 401 Unauthorized.
    """
    if user.get("is_guest") or not user.get("id"):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please sign in or create an account."
        )
    return user

def get_current_user_id(user: Dict[str, Any] = Depends(require_user)) -> int:
    """
    Convenience dependency for endpoints requiring the authenticated user's ID.
    Guarantees user is not guest and returns strictly integer ID.
    """
    return user["id"]
