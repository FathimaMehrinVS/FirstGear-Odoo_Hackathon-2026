from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, BigInteger, Integer, CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.common import TimestampMixin
from app.core.db import Base

ID = BigInteger().with_variant(Integer, "sqlite")
AVAILABILITY_JSON = JSONB().with_variant(JSON, "sqlite")


class Instructor(TimestampMixin, Base):
    __tablename__ = "instructors"
    __table_args__ = (
        CheckConstraint("gender IN ('female','male','other')"),
        CheckConstraint("shift IN ('morning','evening','both')"),
        CheckConstraint("hourly_rate >= 0"),
    )
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    gender: Mapped[str] = mapped_column(String(10))
    shift: Mapped[str] = mapped_column(String(10))
    can_teach_car: Mapped[bool] = mapped_column(server_default=true())
    can_teach_scooter: Mapped[bool] = mapped_column(server_default=true())
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    is_active: Mapped[bool] = mapped_column(server_default=true())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    weekly_availability: Mapped[list[dict]] = mapped_column(
        AVAILABILITY_JSON, nullable=False, default=list, server_default="[]")
    availability_overrides: Mapped[list[dict]] = mapped_column(
        AVAILABILITY_JSON, nullable=False, default=list, server_default="[]")
    availability_version: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")


class InstructorAbsence(Base):
    __tablename__ = "instructor_absences"
    __table_args__ = (CheckConstraint("ends_at > starts_at"),)
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InstructorAttendance(Base):
    __tablename__ = "instructor_attendance"
    __table_args__ = (
        UniqueConstraint("instructor_id", "attendance_date", name="uq_instructor_attendance_day"),
        CheckConstraint("status IN ('present','absent')", name="ck_instructor_attendance_status"),
    )
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id", ondelete="RESTRICT"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
