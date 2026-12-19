from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class EnrollmentCreate(BaseModel):
    learner_id: int
    course_id: int
    primary_instructor_id: int | None = None


class EnrollmentSign(BaseModel):
    signed_name: str = Field(min_length=2, max_length=120)


class EnrollmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    learner_id: int
    course_id: int
    status: str
    lessons_total: int | None
    price_snapshot: Decimal
    primary_instructor_id: int | None
    enrolled_on: date
    signed_name: str | None
    signed_at: datetime | None
    created_at: datetime


class LessonBalance(BaseModel):
    enrollment_id: int
    total: int
    consumed: int
    booked: int
    remaining: int
    extra_lessons: int = 0
