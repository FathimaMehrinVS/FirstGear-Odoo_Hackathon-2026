from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.core.common import TimestampMixin
from app.core.db import Base


class Vehicle(TimestampMixin, Base):
    """Fleet status controls eligibility. Lessons determine slot availability."""

    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("vehicle_type IN ('car', 'scooter')", name="ck_vehicle_type"),
        CheckConstraint(
            "status IN ('active', 'maintenance', 'breakdown', 'retired')",
            name="ck_vehicle_status",
        ),
        CheckConstraint(
            "registration_number <> '' AND registration_number = "
            "upper(replace(replace(registration_number, ' ', ''), '-', ''))",
            name="ck_vehicle_registration",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    registration_number: Mapped[str] = mapped_column(String(20), unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @validates("registration_number")
    def normalize_registration(self, key, value):
        return "".join(value.split()).replace("-", "").upper()
