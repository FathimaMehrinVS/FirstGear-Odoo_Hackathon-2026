from decimal import Decimal
from datetime import date, time
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import require
from app.modules.auth.models import User
from . import service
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


class TimeRange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: time
    end: time


class WeeklyDay(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weekday: int = Field(ge=0, le=6, description="Monday=0 through Sunday=6")
    windows: list[TimeRange] = Field(default_factory=list, max_length=8)
    breaks: list[TimeRange] = Field(default_factory=list, max_length=8)


class DateOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: date
    closed: bool = False
    windows: list[TimeRange] = Field(default_factory=list, max_length=8)
    breaks: list[TimeRange] = Field(default_factory=list, max_length=8)


class AvailabilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    weekly: list[WeeklyDay] = Field(default_factory=list, max_length=7)
    overrides: list[DateOverride] = Field(default_factory=list, max_length=365)


class AttendanceUpdate(BaseModel):
    date: date
    status: Literal["present", "absent"]


@router.get("/me/availability")
def my_availability(actor=Depends(require_roles("instructor")), db=Depends(get_db)):
    return service.get_windows(db, actor)


@router.put("/me/availability")
def update_my_availability(body: AvailabilityUpdate,
                           actor=Depends(require_roles("instructor")), db=Depends(get_db)):
    values = body.model_dump(mode="json")
    return service.set_windows(db, actor, values["weekly"], values["overrides"], body.version)


@router.get("/me/attendance")
def my_attendance(attendance_date: date = Query(alias="date"),
                  actor=Depends(require_roles("instructor")), db=Depends(get_db)):
    return service.get_my_attendance(db, actor, attendance_date)


@router.get("/me/attendance/history")
def my_attendance_history(from_date: date = Query(alias="from"),
                          to_date: date = Query(alias="to"),
                          actor=Depends(require_roles("instructor")), db=Depends(get_db)):
    require(from_date <= to_date, "VALIDATION_ERROR", "Attendance date range is invalid")
    require((to_date - from_date).days < 31, "VALIDATION_ERROR",
            "Attendance history can be requested for one calendar month at a time")
    return service.attendance_history(db, actor, from_date, to_date)


@router.put("/me/attendance")
def record_my_attendance(body: AttendanceUpdate,
                         actor=Depends(require_roles("instructor")), db=Depends(get_db)):
    today = service.LOCAL.now().date()
    require(body.date == today, "VALIDATION_ERROR", "Attendance can only be recorded for today")
    result = service.record_my_attendance(db, actor, body.date, body.status)
    db.commit()
    return result


@router.get("/attendance")
def attendance_roster(attendance_date: date = Query(alias="date"), actor=staff,
                      db=Depends(get_db)):
    return service.attendance_roster(db, attendance_date)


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
