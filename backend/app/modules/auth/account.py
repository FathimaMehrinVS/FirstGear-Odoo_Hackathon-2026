"""Account settings and school-assisted recovery. No codes in URLs or email logs."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import require
from app.core.security import hash_password, verify_password
from .grants import issue, resolve, revoke
from .models import User

account = APIRouter(tags=["Account settings"])


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{7,14}$")


class Change(BaseModel):
    current_password: SecretStr
    password: SecretStr


class Recovery(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    current_password: SecretStr


class Reset(BaseModel):
    token: SecretStr
    password: SecretStr


@account.patch("/auth/me")
def update_profile(body: SettingsUpdate, user=Depends(get_current_user), db=Depends(get_db)):
    name = body.full_name.strip()
    require(len(name) >= 2, "INVALID_NAME", "Enter your display name")
    user.full_name = name
    user.phone = body.phone
    db.commit()
    return {"full_name": user.full_name, "phone": user.phone}


def check_current(user, current):
    require(verify_password(current.get_secret_value(), user.password_hash),
            "INVALID_PASSWORD", "Current password is incorrect", 403)


def replace_password(db, user, password):
    value = password.get_secret_value()
    require(len(value) >= 12 and len(value.encode()) <= 72,
            "INVALID_PASSWORD", "Use at least 12 characters and at most 72 bytes.")
    require(not verify_password(value, user.password_hash), "PASSWORD_REUSED", "Choose a different password")
    user.password_hash = hash_password(value)
    revoke(db, f"reset:{user.id}")
    db.commit()
    return {"changed": True}


@account.post("/auth/password")
def change(body: Change, user=Depends(get_current_user), db=Depends(get_db)):
    check_current(user, body.current_password)
    return replace_password(db, user, body.password)


@account.post("/admin/recovery")
def recovery(body: Recovery, response: Response, owner=Depends(require_roles("owner")), db=Depends(get_db)):
    check_current(owner, body.current_password)
    user = db.scalar(select(User).where(User.email == body.email.strip().lower(),
        User.is_active.is_(True), User.deleted_at.is_(None)).with_for_update())
    require(user and user.id != owner.id, "NOT_FOUND", "Choose another active account", 404)
    response.headers["Cache-Control"] = "no-store"
    code = issue(db, f"reset:{user.id}")
    db.commit()
    return {"token": code}


@account.post("/auth/reset")
def reset(body: Reset, db=Depends(get_db)):
    token = body.token.get_secret_value().strip()
    uid = resolve(db, token, "reset")
    user = db.get(User, uid, with_for_update=True)
    require(user and user.is_active and not user.deleted_at, "NOT_FOUND", "Invalid reset code", 404)
    resolve(db, token, "reset", consume=True)
    return replace_password(db, user, body.password)
