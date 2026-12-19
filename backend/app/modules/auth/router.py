from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import require
from app.core.security import create_access_token, verify_password
from .models import User
from .admin import admin

router = APIRouter(tags=["Authentication"])


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=160)
    password: SecretStr = Field(min_length=1, max_length=72)


@router.post("/auth/login")
def login(body: Login, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    require(user and user.is_active and not user.deleted_at
            and verify_password(body.password.get_secret_value(), user.password_hash),
            "UNAUTHORIZED", "Invalid email or password", 401)
    return {"access_token": create_access_token(user.id, user.password_hash), "token_type": "bearer"}


@router.get("/auth/me")
def me(user=Depends(get_current_user)):
    return dict(id=user.id, full_name=user.full_name, email=user.email, phone=user.phone, role=user.role,
                learner_id=user.learner_id, instructor_id=user.instructor_id)


from .account import account

router.include_router(account)
router.include_router(admin)
