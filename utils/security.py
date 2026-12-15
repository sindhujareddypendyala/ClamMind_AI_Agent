import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from passlib.context import CryptContext
from jose import jwt, JWTError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_WEAK_SECRETS = {
    "",
    "secret",
    "changeme",
    "change_me",
    "your_secret_here",
    "generate_a_random_64_character_hex_secret_here",
    "calmmind_production_grade_jwt_secret_key_32_bytes_minimum",
}


def validate_jwt_config() -> str:
    """
    Validates JWT_SECRET configuration.
    Fails fast at startup if ENVIRONMENT=production and JWT_SECRET is missing or weak.
    In non-production environments, generates an ephemeral per-process random secret if unset.
    """
    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    secret = os.getenv("JWT_SECRET", "").strip()

    if env == "production":
        if not secret or len(secret) < 32 or secret.lower() in _WEAK_SECRETS:
            raise RuntimeError(
                "CRITICAL: JWT_SECRET must be set to a cryptographically strong value (>= 32 chars) when ENVIRONMENT=production."
            )
        return secret

    if not secret:
        # Ephemeral dev/test secret per process (never hardcoded)
        secret = secrets.token_hex(32)
        os.environ["JWT_SECRET"] = secret
    return secret


JWT_SECRET = validate_jwt_config()
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against a bcrypt hash safely within bcrypt's 72-byte limit."""
    if not plain_password or not hashed_password:
        return False
    if len(plain_password.encode("utf-8")) > 72:
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hashes a plaintext password using bcrypt."""
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
    return pwd_context.hash(password)


def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    Enforces minimum password security rules and bcrypt's 72-byte ceiling:
    - Minimum 8 characters
    - Maximum 72 UTF-8 bytes (bcrypt limit)
    - At least one alphabet character
    - At least one numeric digit
    """
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password.encode("utf-8")) > 72:
        return False, "Password must not exceed 72 bytes."
    if not re.search(r"[A-Za-z]", password):
        return False, "Password must contain at least one letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one number."
    return True, ""


def hash_token(token: str) -> str:
    """Returns SHA-256 hex digest of an opaque refresh token for secure DB storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generates a short-lived signed JWT access token."""
    to_encode = data.copy()
    now = datetime.utcnow()
    expire = now + (expires_delta if expires_delta else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "iat": now})
    secret = os.getenv("JWT_SECRET", JWT_SECRET)
    return jwt.encode(to_encode, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates a JWT access token."""
    try:
        secret = os.getenv("JWT_SECRET", JWT_SECRET)
        payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        return None


def generate_secure_token(nbytes: int = 32) -> str:
    """Generates a cryptographically strong URL-safe random string."""
    return secrets.token_urlsafe(nbytes)
