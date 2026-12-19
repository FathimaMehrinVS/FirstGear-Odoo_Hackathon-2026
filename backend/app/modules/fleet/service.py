from datetime import timezone

from sqlalchemy import inspect, select

from app.core.errors import Conflict, NotFound, require
from app.modules.scheduling.models import Lesson
from .models import Vehicle


def get_vehicle(db, vehicle_id, *, lock=False):
    query = select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.deleted_at.is_(None))
    vehicle = db.scalar(query.with_for_update() if lock else query)
    if vehicle is None:
        raise NotFound("Vehicle not found")
    return vehicle


def check_unassigned(db, vehicle_id):
    if not inspect(db.connection()).has_table("lessons"):
        return
    assigned = db.scalar(select(Lesson.id).where(
        Lesson.vehicle_id == vehicle_id, Lesson.status == "scheduled"
    ).limit(1))
    if assigned is not None:
        raise Conflict("VEHICLE_ASSIGNED", "Reassign scheduled lessons first")


def find_free_vehicles(db, vehicle_type, start, end, exclude_lesson_id=None):
    require(start.utcoffset() is not None and end.utcoffset() is not None,
            "INVALID_INTERVAL", "Include time zone offsets")
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    require(start < end, "INVALID_INTERVAL", "End must be after start")
    require(inspect(db.connection()).has_table("lessons"),
            "SCHEDULING_UNAVAILABLE", "Lesson schedule is not installed", 503)
    overlap = select(Lesson.id).where(
        Lesson.vehicle_id == Vehicle.id,
        Lesson.status.in_(("scheduled", "completed")),
        Lesson.starts_at < end, Lesson.ends_at > start,
    )
    if exclude_lesson_id is not None:
        overlap = overlap.where(Lesson.id != exclude_lesson_id)
    return db.scalars(select(Vehicle).where(
        Vehicle.deleted_at.is_(None), Vehicle.status == "active",
        Vehicle.vehicle_type == vehicle_type, ~overlap.exists(),
    ).order_by(Vehicle.id)).all()
