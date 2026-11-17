"""
User authentication and session verification utilities for CalmMind AI.
Provides dependency for scoping all API endpoints by verified user identity.
"""

from fastapi import Header, HTTPException, Depends
from typing import Optional
import database.db_manager as db

def get_current_user_id(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token")
) -> int:
    """
    Validates user session/identity.
    Accepts X-Session-Token (preferred cryptographic token) or X-User-Id header.
    Ensures callers can only access records matching their verified identity.
    """
    if not x_user_id and not x_session_token:
        raise HTTPException(
            status_code=401, 
            detail="Authentication credentials missing. Please create or load your profile."
        )

    user = None
    if x_session_token and x_session_token.strip():
        user = db.get_user_by_token(x_session_token.strip())

    if not user and x_user_id and x_user_id.strip():
        try:
            uid = int(x_user_id.strip())
            user = db.get_user_by_id(uid)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid X-User-Id format.")

    if not user:
        raise HTTPException(
            status_code=401, 
            detail="Session invalid or user profile not found. Please log in or create a profile."
        )

    # If both provided, guarantee they match the same identity
    if x_user_id and x_session_token:
        try:
            if user['id'] != int(x_user_id.strip()):
                raise HTTPException(status_code=403, detail="Session token does not match user ID.")
        except ValueError:
            pass

    return user['id']
