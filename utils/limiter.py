from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from utils.security import decode_access_token


def get_user_or_ip_key(request: Request) -> str:
    """
    Rate-limiting key function scoping chat requests per authenticated user_id
    when a valid Bearer JWT is present, falling back to client IP otherwise.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            return f"user:{payload['sub']}"
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(key_func=get_remote_address)
