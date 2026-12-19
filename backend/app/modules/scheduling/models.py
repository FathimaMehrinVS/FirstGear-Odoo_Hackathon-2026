from datetime import datetime

from sqlalchemy import SmallInteger, UniqueConstraint, CheckConstraint, DateTime, ForeignKey, String, Text, false, func
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.common import TimestampMixin
from app.core.db import Base
from app.modules.instructors.models import ID


class Lesson(TimestampMixin, Base):
    __tablename__ = "lessons"
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("enrollments.id"))
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"))
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id"))
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    lesson_type: Mapped[str] = mapped_column(String(15))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(15), server_default="scheduled")
    is_pickup: Mapped[bool] = mapped_column(server_default=false())
    pickup_address: Mapped[str | None] = mapped_column(Text)
    instructor_remarks: Mapped[str | None] = mapped_column(Text)
    needs_attention: Mapped[bool] = mapped_column(server_default=false())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(String(200))
    idempotency_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    version: Mapped[int] = mapped_column(server_default="1")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (
        CheckConstraint("ends_at > starts_at"),
        CheckConstraint("status IN ('scheduled','completed','cancelled','late_cancelled','no_show')"),
        CheckConstraint("lesson_type IN ('trial','course','extra','refresher','simulator','theory','test_day')"),
    )


for resource in ("instructor", "learner", "vehicle"):
    key = Lesson.__table__.c[resource + "_id"]
    condition = "status IN ('scheduled','completed')"
    if resource == "vehicle":
        condition += " AND vehicle_id IS NOT NULL"
    Lesson.__table__.append_constraint(ExcludeConstraint(
        (key, "="), (func.tstzrange(Lesson.starts_at, Lesson.ends_at, "[)"), "&&"),
        where=condition, name=f"ex_{resource}_overlap",
    ).ddl_if(dialect="postgresql"))
class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    vehicle_type: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(server_default="0")


class LessonSkillRating(Base):
    __tablename__ = "lesson_skill_ratings"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5"), UniqueConstraint("lesson_id", "skill_id"))
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"))
    rating: Mapped[int] = mapped_column(SmallInteger)
