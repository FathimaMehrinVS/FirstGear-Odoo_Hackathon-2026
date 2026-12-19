from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer, String, false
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
