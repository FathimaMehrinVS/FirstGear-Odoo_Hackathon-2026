from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, Computed, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import ColumnElement

from app.core.common import TimestampMixin
from app.core.db import Base


class EligibilityDate(ColumnElement):
    type = Date()
    inherit_cache = False


@compiles(EligibilityDate)
def eligibility_sql(element, compiler, **kw):
    return "ll_issued_on + 30"


@compiles(EligibilityDate, "sqlite")
def eligibility_sqlite(element, compiler, **kw):
    return "date(ll_issued_on, '+30 days')"


class LicenceApplication(TimestampMixin, Base):
    __tablename__ = "licence_applications"
    __table_args__ = (CheckConstraint(
        "stage IN ('docs_pending','docs_collected','ll_applied','ll_issued',"
        "'dl_test_booked','dl_passed','dl_failed')"),)
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), unique=True)
    stage: Mapped[str] = mapped_column(String(20), server_default="docs_pending")
    ll_number: Mapped[str | None] = mapped_column(String(30))
    ll_issued_on: Mapped[date | None]
    dl_eligible_from: Mapped[date | None] = mapped_column(Date, Computed(EligibilityDate(), persisted=True))
    ll_expires_on: Mapped[date | None]


class LicenceTestAttempt(Base):
    __tablename__ = "licence_test_attempts"
    __table_args__ = (
        CheckConstraint("test_type IN ('ll','dl')"),
        CheckConstraint("attempt_no > 0"),
        CheckConstraint("result IN ('pending','passed','failed')"),
        UniqueConstraint("licence_application_id", "test_type", "attempt_no"),
    )
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    licence_application_id: Mapped[int] = mapped_column(ForeignKey("licence_applications.id"))
    test_type: Mapped[str] = mapped_column(String(5))
    attempt_no: Mapped[int]
    test_date: Mapped[date]
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"))
    result: Mapped[str] = mapped_column(String(10), server_default="pending")
