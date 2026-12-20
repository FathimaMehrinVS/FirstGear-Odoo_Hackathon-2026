from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.modules.learners.models import Learner


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("vehicle_type IN ('car','scooter')", name="ck_courses_vehicle_type"),
        CheckConstraint("price >= 0", name="ck_courses_price_nonnegative"),
        CheckConstraint("lesson_count IS NULL OR lesson_count >= 0", name="ck_courses_lesson_count_nonnegative"),
        CheckConstraint("lesson_minutes > 0", name="ck_courses_lesson_minutes_positive"),
        CheckConstraint("extra_lesson_price >= 0", name="ck_courses_extra_price_nonnegative"),
        CheckConstraint("gst_rate >= 0", name="ck_courses_gst_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(10), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_per_lesson: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    lesson_count: Mapped[int | None] = mapped_column()
    lesson_minutes: Mapped[int] = mapped_column(nullable=False)
    simulator_sessions: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    includes_licence: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    includes_pickup: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    extra_lesson_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("450.00"), server_default="450")
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("18.00"), server_default="18")
    min_age: Mapped[int] = mapped_column(nullable=False, default=18, server_default="18")
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default="true")


class Enquiry(Base):
    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint("source IN ('call','walk_in','whatsapp')", name="ck_enquiries_source"),
        CheckConstraint("status IN ('new','contacted','trial_scheduled','trial_done','converted','lost')", name="ck_enquiries_status"),
        Index("ix_enquiries_status_follow_up", "status", "follow_up_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(160))
    source: Mapped[str] = mapped_column(String(15), nullable=False)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"))
    has_learner_licence: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    preferred_time: Mapped[str | None] = mapped_column(String(40))
    pickup_address: Mapped[str | None] = mapped_column(Text)
    wants_trial: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new", server_default="new")
    follow_up_on: Mapped[date | None] = mapped_column(Date)
    lost_reason: Mapped[str | None] = mapped_column(String(200))
    learner_id: Mapped[int | None] = mapped_column(ForeignKey("learners.id", ondelete="RESTRICT"), unique=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    learner: Mapped["Learner | None"] = relationship()
    course: Mapped[Course | None] = relationship()
