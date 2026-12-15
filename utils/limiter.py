from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from utils.security import decode_access_token


def get_client_ip(request: Request) -> str:
    """
    Extracts the originating client IP behind Vercel's /api/* reverse proxy.
    Uses the first IP from X-Forwarded-For when present, falling back to direct peer IP.
    """
    xff = request.headers.get("X-Forwarded-For") or request.headers.get("x-forwarded-for")
    if xff:
        first_ip = xff.split(",")[0].strip()
        if first_ip:
            return first_ip
    return get_remote_address(request)


def get_user_or_ip_key(request: Request) -> str:
    """
    Rate-limiting key function scoping chat requests per authenticated user_id
    when a valid Bearer JWT is present, falling back to first X-Forwarded-For IP.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            return f"user:{payload['sub']}"
    return f"ip:{get_client_ip(request)}"


limiter = Limiter(key_func=get_client_ip)
