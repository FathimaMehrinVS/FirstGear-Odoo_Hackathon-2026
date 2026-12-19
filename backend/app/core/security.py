from datetime import datetime, timedelta, timezone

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


def create_access_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"sub": str(user_id), "exp": expires},
                      settings.jwt_secret.get_secret_value(), algorithm="HS256")


def decode_token(token: str) -> int:
    try:
        claims = jwt.decode(token, settings.jwt_secret.get_secret_value(),
                            algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise AppError(401, "UNAUTHORIZED", "Invalid or expired token") from None
