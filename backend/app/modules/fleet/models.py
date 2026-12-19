from datetime import date, datetime

from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, false, func
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.core.common import TimestampMixin
from app.core.db import Base


def normalize_plate(value: str) -> str:
    return "".join(value.split()).replace("-", "").upper()


class Vehicle(TimestampMixin, Base):
    """Fleet status controls eligibility. Lessons determine slot availability."""

    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("odometer_km >= 0", name="ck_vehicle_odometer"),
        CheckConstraint("length(registration_no) <= 15", name="ck_vehicle_plate_length"),
        CheckConstraint("vehicle_type IN ('car', 'scooter')", name="ck_vehicle_type"),
        CheckConstraint(
            "status IN ('active', 'in_service', 'breakdown', 'retired')",
            name="ck_vehicle_status",
        ),
        CheckConstraint(
            "registration_no <> '' AND registration_no = "
            "upper(replace(replace(registration_no, ' ', ''), '-', ''))",
            name="ck_vehicle_registration",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    registration_no: Mapped[str] = mapped_column(String(15), unique=True)
    display_name: Mapped[str] = mapped_column(String(30))
    vehicle_type: Mapped[str] = mapped_column(String(10))
    model: Mapped[str | None] = mapped_column(String(60))
    is_dual_control: Mapped[bool] = mapped_column(server_default=false())
    status: Mapped[str] = mapped_column(String(15), server_default="active")
    insurance_expires_on: Mapped[date | None]
    puc_expires_on: Mapped[date | None]
    fitness_expires_on: Mapped[date | None]
    next_service_due_on: Mapped[date | None]
    odometer_km: Mapped[int | None]
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @validates("registration_no")
    def normalize_registration(self, key, value):
        return normalize_plate(value)


class VehicleEvent(Base):
    __tablename__ = "vehicle_events"
    __table_args__ = (
        CheckConstraint("event_type IN ('service','fuel','repair','breakdown','insurance','puc')"),
        CheckConstraint("cost >= 0 AND odometer_km >= 0"),
    )
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(20))
    event_date: Mapped[date]
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")
    odometer_km: Mapped[int | None]
    notes: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrafficFine(Base):
    __tablename__ = "traffic_fines"
    __table_args__ = (
        CheckConstraint("status IN ('unassigned','assigned','paid')"),
        CheckConstraint("amount >= 0"),
    )
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    offence_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    description: Mapped[str | None] = mapped_column(String(200))
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"))
    instructor_id: Mapped[int | None] = mapped_column(ForeignKey("instructors.id"))
    status: Mapped[str] = mapped_column(String(15), server_default="unassigned")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
