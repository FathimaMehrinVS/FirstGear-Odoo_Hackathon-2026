from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import require
from app.modules.auth.models import User
from .models import Instructor

router = APIRouter(prefix="/instructors", tags=["Instructors"])
staff = Depends(require_roles("owner", "staff"))


class Profile(BaseModel):
    user_id: int
    gender: Literal["female", "male", "other"]
    shift: Literal["morning", "evening", "both"]
    hourly_rate: Decimal = Field(ge=0, max_digits=8, decimal_places=2)
    can_teach_car: bool = True
    can_teach_scooter: bool = True


@router.post("", status_code=201)
def register(profile: Profile, actor=Depends(require_roles("owner")), db=Depends(get_db)):
    user = db.get(User, profile.user_id)
    require(user and user.role == "instructor" and user.is_active and not user.deleted_at,
            "INVALID_INSTRUCTOR", "Select an active instructor account")
    require(profile.can_teach_car or profile.can_teach_scooter,
            "VALIDATION_ERROR", "Choose a vehicle qualification")
    instructor = Instructor(**profile.model_dump())
    db.add(instructor)
    db.commit()
    return {"id": instructor.id}


@router.get("")
def roster(actor=staff, db=Depends(get_db)):
    query = select(Instructor.id, User.full_name, Instructor.shift, Instructor.gender,
                   Instructor.can_teach_car, Instructor.can_teach_scooter).join(User).where(
        Instructor.is_active, Instructor.deleted_at.is_(None),
        User.is_active, User.deleted_at.is_(None), User.role == "instructor")
    return db.execute(query.order_by(User.full_name, Instructor.id)).mappings().all()
@router.get("/unassigned")
def unassigned(actor=Depends(require_roles("owner")), db=Depends(get_db)):
    query = select(User.id, User.full_name).where(
        User.role == "instructor", User.is_active, User.deleted_at.is_(None),
        ~select(Instructor.id).where(Instructor.user_id == User.id).exists(),
    ).order_by(User.full_name, User.id)
    return db.execute(query).mappings().all()
