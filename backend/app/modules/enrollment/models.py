from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.modules.learners.models import Learner
    from app.modules.crm.models import Course


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        CheckConstraint("status IN ('active','completed','cancelled')", name="ck_enrollments_status"),
        CheckConstraint("price_snapshot >= 0", name="ck_enrollments_price_nonnegative"),
        Index("ux_enrollments_active", "learner_id", "course_id", unique=True, postgresql_where=text("status = 'active'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="RESTRICT"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="active", server_default="active")
    lessons_total: Mapped[int | None] = mapped_column()
    price_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    primary_instructor_id: Mapped[int | None] = mapped_column(ForeignKey("instructors.id", ondelete="RESTRICT"))
    enrolled_on: Mapped[date] = mapped_column(Date, nullable=False, server_default=func.current_date())
    signed_name: Mapped[str | None] = mapped_column(String(120))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    learner: Mapped["Learner"] = relationship(back_populates="enrollments")
    course: Mapped["Course"] = relationship()


class ConversionReceipt(Base):
    """Stable reference for a CRM conversion, even after later enrollment changes."""
    __tablename__ = "conversion_receipts"
    enquiry_id: Mapped[int] = mapped_column(ForeignKey("enquiries.id"), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), unique=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), unique=True)
    licence_application_id: Mapped[int | None] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), ForeignKey("licence_applications.id"))
    activation_state: Mapped[str] = mapped_column(String(10), nullable=False, default="pending", server_default="pending")
    request_key: Mapped[str] = mapped_column(String(100), unique=True)
