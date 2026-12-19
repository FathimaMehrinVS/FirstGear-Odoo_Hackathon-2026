from fastapi import Depends
from fastapi.security import HTTPBearer
from sqlalchemy import text

from app.modules.auth.models import User
from .db import get_db
from .errors import require
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials=Depends(bearer), db=Depends(get_db)):
    require(credentials, "UNAUTHORIZED", "Sign in required", 401)
    user = db.get(User, decode_token(credentials.credentials))
    require(user and user.is_active and not user.deleted_at, "UNAUTHORIZED", "Sign in required", 401)
    user.learner_id = None
    user.instructor_id = None
    queries = {
        "learner": "SELECT id FROM learners WHERE user_id=:uid AND deleted_at IS NULL",
        "instructor": "SELECT id FROM instructors WHERE user_id=:uid AND deleted_at IS NULL AND is_active",
    }
    if user.role in queries:
        profile_id = db.scalar(text(queries[user.role]), {"uid": user.id})
        require(profile_id is not None, "FORBIDDEN", "Active profile required", 403)
        setattr(user, user.role + "_id", profile_id)
    return user


def require_roles(*roles):
    def guard(user=Depends(get_current_user)):
        require(user.role in roles, "FORBIDDEN", "Access denied", 403)
        return user
    return guard
