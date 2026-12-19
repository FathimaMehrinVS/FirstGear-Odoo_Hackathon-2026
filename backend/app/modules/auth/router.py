from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, text

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import require
from app.core.security import create_access_token, verify_password
from .models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=160)
    password: SecretStr = Field(min_length=1, max_length=72)


@router.post("/login")
def login(body: Login, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    require(user and user.is_active and not user.deleted_at
            and verify_password(body.password.get_secret_value(), user.password_hash),
            "UNAUTHORIZED", "Invalid email or password", 401)
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


@router.get("/me")
def me(user=Depends(get_current_user), db=Depends(get_db)):
    profile = dict(id=user.id, full_name=user.full_name, email=user.email, role=user.role,
                   learner_id=None, instructor_id=None)
    queries = {
        "learner": "SELECT id FROM learners WHERE user_id = :uid",
        "instructor": "SELECT id FROM instructors WHERE user_id = :uid",
    }
    if user.role in queries:
        profile[user.role + "_id"] = db.scalar(text(queries[user.role]), {"uid": user.id})
    return profile
