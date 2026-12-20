from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import require
from app.core.security import hash_password
from app.modules.crm.models import Course
from app.modules.crm.schemas import CourseOut
from app.modules.enrollment.models import Enrollment
from app.modules.instructors.models import Instructor
from app.modules.learners.models import Learner
from .grants import issue, provision, resolve, revoke
from .models import AccessGrant, User

admin = APIRouter(tags=["Account administration"])
owner = Depends(require_roles("owner"))
office = Depends(require_roles("owner", "staff"))


class InstructorInvitationProfile(BaseModel):
    gender: Literal["female", "male", "other"]
    shift: Literal["morning", "evening", "both"]
    hourly_rate: Decimal = Field(ge=0, max_digits=8, decimal_places=2)
    can_teach_car: bool = True
    can_teach_scooter: bool = True


class Invitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["instructor", "staff", "learner"]
    email: str = Field(max_length=160)
    full_name: str = Field(default="", max_length=120)
    learner_id: int | None = None
    instructor_profile: InstructorInvitationProfile | None = None


class Activation(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    token: SecretStr
    password: SecretStr


class AccountState(BaseModel):
    is_active: bool


class Pricing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    lesson_minutes: int = Field(gt=0, le=420, multiple_of=15)
    lesson_count: int | None = Field(default=None, gt=0)


class CourseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    name: str = Field(min_length=2, max_length=80)
    vehicle_type: Literal["car", "scooter"]
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_per_lesson: bool = False
    lesson_count: int | None = Field(default=None, gt=0)
    lesson_minutes: int = Field(default=60, gt=0, le=420, multiple_of=15)
    simulator_sessions: int = Field(default=0, ge=0)
    includes_licence: bool = False
    includes_pickup: bool = False
    extra_lesson_price: Decimal = Field(default=Decimal("450.00"), ge=0, max_digits=10, decimal_places=2)
    gst_rate: Decimal = Field(default=Decimal("18.00"), ge=0, max_digits=5, decimal_places=2)
    min_age: int = Field(default=18, ge=1, le=100)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_package(self):
        if self.is_per_lesson:
            if self.lesson_count is not None or self.lesson_minutes != 60:
                raise ValueError("Per-lesson courses use 60-minute lessons and no fixed lesson count.")
        elif self.lesson_count is None:
            raise ValueError("A course package must include a lesson count.")
        return self


@admin.post("/admin/invitations")
def invite(body: Invitation, response: Response, actor=office, db=Depends(get_db),
           key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64)):
    require((actor.role == "owner" and body.role != "learner")
            or (actor.role == "staff" and body.role == "learner"),
            "FORBIDDEN", "Staff invite learners; owner manages staff and instructors", 403)
    require((body.role == "instructor") == (body.instructor_profile is not None),
            "INVALID_PROFILE", "Instructor invitations must include profile details", 422)
    response.headers["Cache-Control"] = "no-store"
    request_key = f"{actor.id}:{key}"
    learner = None
    if body.role == "learner":
        learner = db.scalar(select(Learner).where(Learner.id == body.learner_id,
            Learner.deleted_at.is_(None), Learner.status == "active").with_for_update())
        require(learner and db.scalar(select(Enrollment.id).where(
            Enrollment.learner_id == learner.id, Enrollment.status == "active")),
            "NOT_FOUND", "Active enrollment required", 404)
        require(learner.email and learner.email.strip().lower() == body.email.strip().lower(),
                "CONTACT_REQUIRED", "Verify learner email before invitation", 422)
    else:
        require(body.full_name.strip() and body.learner_id is None, "INVALID_PROFILE", "Name required")
    previous = db.scalar(select(AccessGrant).where(AccessGrant.request_key == request_key))
    if previous:
        user = db.get(User, int(previous.subject.split(":")[1]))
        require(user and user.role == body.role and user.email == body.email.strip().lower()
                and (not learner or learner.user_id == user.id),
                "IDEMPOTENCY_CONFLICT", "Key already used", 409)
        if body.role == "instructor":
            profile = db.scalar(select(Instructor).where(Instructor.user_id == user.id))
            require(profile is not None and all(
                getattr(profile, field) == value
                for field, value in body.instructor_profile.model_dump().items()),
                "IDEMPOTENCY_CONFLICT", "Invitation profile changed", 409)
        return {"user_id": user.id, "state": "pending"}
    user = db.get(User, learner.user_id, with_for_update=True) if learner and learner.user_id else None
    if not learner:
        user = db.scalar(select(User).where(User.email == body.email.strip().lower()).with_for_update())
    if user:
        require(user.password_hash == "!" and not user.is_active and not user.deleted_at
                and user.role == body.role and user.email == body.email.strip().lower(),
                "ACCOUNT_EXISTS", "Account already linked", 409)
    else:
        user = provision(db, learner.full_name if learner else body.full_name, body.email, body.role)
        if learner:
            learner.user_id = user.id
    if body.role == "instructor":
        profile = db.scalar(select(Instructor).where(Instructor.user_id == user.id).with_for_update())
        if profile is None:
            db.add(Instructor(user_id=user.id, **body.instructor_profile.model_dump()))
            db.flush()
        else:
            require(all(getattr(profile, field) == value
                        for field, value in body.instructor_profile.model_dump().items()),
                    "ACCOUNT_EXISTS", "Instructor profile already exists with different details", 409)
    if learner:
        learner.email = user.email
    token = issue(db, f"activate:{user.id}", request_key)
    db.commit()
    return {"user_id": user.id, "state": "pending", "token": token}


@admin.post("/auth/activate")
def activate(body: Activation, db=Depends(get_db)):
    password = body.password.get_secret_value()
    require(len(password) >= 12 and len(password.encode()) <= 72, "INVALID_PASSWORD",
            "Use at least 12 characters and at most 72 bytes")
    uid = resolve(db, body.token.get_secret_value(), "activate")
    user = db.get(User, uid, with_for_update=True)
    require(user and not user.deleted_at and not user.is_active and user.password_hash == "!"
            and user.email == body.email.strip().lower(),
            "INVALID_INVITE", "Invalid invitation", 409)
    resolve(db, body.token.get_secret_value(), "activate", consume=True)
    if user.role == "learner":
        learner_id = db.scalar(select(Learner.id).where(Learner.user_id == uid, Learner.deleted_at.is_(None),
                Learner.status == "active", Learner.email == user.email))
        require(learner_id,
                "INVALID_INVITE", "Contact changed", 409)
        from app.modules.enrollment.models import ConversionReceipt, Enrollment
        enrollment_ids = select(Enrollment.id).where(Enrollment.learner_id == learner_id)
        receipts = db.scalars(select(ConversionReceipt).where(
            ConversionReceipt.enrollment_id.in_(enrollment_ids)).with_for_update()).all()
        for receipt in receipts:
            receipt.activation_state = "active"
    user.password_hash = hash_password(password)
    user.is_active = True
    db.commit()
    return {"state": "active"}


@admin.patch("/admin/users/{uid}")
def change_state(uid: int, body: AccountState, actor=owner, db=Depends(get_db)):
    user = db.get(User, uid, with_for_update=True)
    require(user and not user.deleted_at and user.role != "owner", "NOT_FOUND", "Account unavailable", 404)
    require(not body.is_active or user.password_hash != "!", "ACTIVATION_REQUIRED", "Activate first", 409)
    user.is_active = body.is_active
    revoke(db, f"activate:{uid}")
    db.commit()
    return {"user_id": uid, "is_active": user.is_active}


@admin.patch("/admin/courses/{cid}")
def update_course(cid: int, body: Pricing, actor=owner, db=Depends(get_db)):
    course = db.get(Course, cid, with_for_update=True)
    require(course, "NOT_FOUND", "Course not found", 404)
    require((body.lesson_count is None) == course.is_per_lesson, "INVALID_PACKAGE", "Check lesson count")
    require(not course.is_per_lesson or body.lesson_minutes == 60, "INVALID_PACKAGE", "Use hourly sessions")
    for field, value in body.model_dump().items():
        setattr(course, field, value)
    db.commit()
    return {"id": cid, **body.model_dump()}


@admin.post("/admin/courses", response_model=CourseOut, status_code=201)
def create_course(body: CourseCreate, actor=owner, db=Depends(get_db)):
    require(db.scalar(select(Course.id).where(Course.code == body.code)) is None,
            "COURSE_CODE_EXISTS", "A course already uses this code", 409)
    course = Course(**body.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@admin.delete("/admin/courses/{cid}")
def deactivate_course(cid: int, actor=owner, db=Depends(get_db)):
    course = db.scalar(select(Course).where(Course.id == cid).with_for_update())
    require(course, "NOT_FOUND", "Course not found", 404)
    course.is_active = False
    db.commit()
    return {"id": cid, "is_active": False}
