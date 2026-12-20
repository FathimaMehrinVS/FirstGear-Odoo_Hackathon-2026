from datetime import date, datetime, timezone
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import (AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field,
                      StringConstraints, computed_field, model_validator)
from sqlalchemy import func, select

from app.core.common import Page
from app.core.config import settings
from app.core.db import get_db
from app.core.deps import require_roles
from .models import Vehicle, normalize_plate
from .recovery import change_availability
from .service import check_unassigned, find_free_vehicles, get_vehicle

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])
owner = Depends(require_roles("owner"))
staff = Depends(require_roles("owner", "staff"))
Kind = Literal["car", "scooter"]
Status = Literal["active", "in_service", "breakdown", "retired"]
Plate = Annotated[str, Field(max_length=15, pattern="^[A-Z0-9]+$"),
                  BeforeValidator(lambda v: normalize_plate(v) if isinstance(v, str) else v)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
LOCAL = ZoneInfo(settings.timezone)


class Details(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str | None = Field(None, max_length=60)
    odometer_km: int | None = Field(None, ge=0, le=2147483647, strict=True)
    insurance_expires_on: date | None = None
    puc_expires_on: date | None = None
    fitness_expires_on: date | None = None
    next_service_due_on: date | None = None


class VehicleInput(Details):
    registration_no: Plate
    display_name: Name
    is_dual_control: bool = False
    vehicle_type: Kind
    status: Status = "active"


class VehicleEdit(Details):
    registration_no: Plate | None = None
    display_name: Name | None = None
    is_dual_control: bool | None = None
    status: Status | None = None
    vehicle_type: Kind | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        required = self.model_fields_set - Details.model_fields.keys()
        if not self.model_fields_set or any(getattr(self, k) is None for k in required):
            raise ValueError("Supply a change and keep required fields non-null")
        return self


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class VehicleView(Details):
    model_config = ConfigDict(from_attributes=True)
    id: int
    registration_no: str
    display_name: str
    is_dual_control: bool
    vehicle_type: Kind
    status: Status

    @computed_field
    @property
    def due_flags(self) -> dict[str, Literal["red", "amber", "green"] | None]:
        today = datetime.now(LOCAL).date()
        flags = {}
        for key in ("insurance_expires_on", "puc_expires_on", "fitness_expires_on", "next_service_due_on"):
            due = getattr(self, key)
            if due is None:
                flags[key] = None
            else:
                days = (due - today).days
                flags[key] = "red" if days <= 7 else "amber" if days <= 14 else "green"
        return flags


@router.post("", status_code=201, response_model=VehicleView)
def register(body: VehicleInput, actor=owner, db=Depends(get_db)):
    vehicle = Vehicle(**body.model_dump())
    db.add(vehicle)
    db.commit()
    return vehicle


@router.get("", response_model=Page[VehicleView])
def list_vehicles(vehicle_type: Kind | None = None, status: Status | None = None,
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  actor=staff, db=Depends(get_db)):
    filters = [Vehicle.deleted_at.is_(None)]
    if vehicle_type:
        filters.append(Vehicle.vehicle_type == vehicle_type)
    if status:
        filters.append(Vehicle.status == status)
    total = db.scalar(select(func.count(Vehicle.id)).where(*filters))
    items = db.scalars(select(Vehicle).where(*filters).order_by(Vehicle.id)
                       .offset((page - 1) * page_size).limit(page_size)).all()
    return dict(items=items, total=total, page=page, page_size=page_size)


@router.get("/availability", response_model=list[VehicleView])
def availability(vehicle_type: Kind, start: AwareDatetime, end: AwareDatetime,
                 exclude_lesson_id: int | None = Query(None, gt=0), actor=staff, db=Depends(get_db)):
    return find_free_vehicles(db, vehicle_type, start, end, exclude_lesson_id)


@router.get("/{vehicle_id}", response_model=VehicleView)
def detail(vehicle_id: int, actor=staff, db=Depends(get_db)):
    return get_vehicle(db, vehicle_id)


@router.patch("/{vehicle_id}", response_model=VehicleView)
def edit(vehicle_id: int, body: VehicleEdit, actor=owner, db=Depends(get_db)):
    vehicle = get_vehicle(db, vehicle_id, lock=True)
    if body.status == "retired" or (body.vehicle_type and body.vehicle_type != vehicle.vehicle_type):
        check_unassigned(db, vehicle_id)
    if body.status:
        change_availability(db, vehicle, body.status)
    for key, value in body.model_dump(exclude_unset=True, exclude={"status"}).items():
        setattr(vehicle, key, value)
    db.commit()
    return vehicle


@router.patch("/{vehicle_id}/status", response_model=VehicleView)
def change_status(vehicle_id: int, body: StatusChange, actor=owner, db=Depends(get_db)):
    vehicle = get_vehicle(db, vehicle_id, lock=True)
    if body.status == "retired":
        check_unassigned(db, vehicle_id)
    change_availability(db, vehicle, body.status)
    db.commit()
    return vehicle


@router.delete("/{vehicle_id}", status_code=204)
def remove(vehicle_id: int, actor=owner, db=Depends(get_db)):
    vehicle = get_vehicle(db, vehicle_id, lock=True)
    check_unassigned(db, vehicle_id)
    vehicle.deleted_at = datetime.now(timezone.utc)
    db.commit()
