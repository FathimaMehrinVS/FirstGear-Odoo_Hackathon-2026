from datetime import datetime, timedelta, timezone

import hmac
import bcrypt
import jwt

from .config import settings
from .errors import AppError


def hash_password(password: str) -> str:
    raw = password.encode()
    if not 1 <= len(raw) <= 72:
        raise ValueError("Expected 1 to 72 password bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    raw = password.encode()
    return 1 <= len(raw) <= 72 and bcrypt.checkpw(raw, hashed.encode())


def session_version(password_hash: str) -> str:
    # A password change invalidates all tokens signed for the previous credential.
    return hmac.digest(settings.jwt_secret.get_secret_value().encode(),
                       b"session:" + password_hash.encode(), "sha256").hex()


def create_access_token(user_id: int, password_hash: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"sub": str(user_id), "exp": expires, "ver": session_version(password_hash)},
                      settings.jwt_secret.get_secret_value(), algorithm="HS256")


def decode_token(token: str) -> tuple[int, str]:
    try:
        claims = jwt.decode(token, settings.jwt_secret.get_secret_value(),
                            algorithms=["HS256"], options={"require": ["exp", "sub", "ver"]})
        return int(claims["sub"]), claims["ver"]
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise AppError(401, "UNAUTHORIZED", "Invalid or expired token") from None
