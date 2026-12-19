"""Fleet adapter to scheduling. Replace the fallback when M1 exposes reassign."""
from datetime import datetime, timezone
from types import SimpleNamespace
from sqlalchemy import inspect, select
from app.modules.notifications.service import notify_learner
from .models import Vehicle, VehicleEvent


def change_availability(db, vehicle, status):
    from app.modules.scheduling import service as scheduling
    from app.modules.scheduling.models import Lesson
    from app.modules.licensing.models import LicenceTestAttempt

    previous = vehicle.status
    vehicle.status = status
    if previous == status or status not in ("in_service", "breakdown"):
        return
    if not inspect(db.connection()).has_table("vehicle_events"):
        # Standalone vehicle-only installs cannot recover reservations.
        # Still take unsafe vehicles offline even before event migrations land.
        return
    now = datetime.now(timezone.utc)
    event = VehicleEvent(vehicle_id=vehicle.id, event_date=now.astimezone(scheduling.LOCAL).date(),
                         event_type="service" if status == "in_service" else "breakdown")
    db.add(event)
    db.flush()
    if hasattr(scheduling, "reassign"):
        return scheduling.reassign(db, "vehicle", vehicle.id, now, None, event.id)

    affected = db.scalars(select(Lesson).where(
        Lesson.vehicle_id == vehicle.id, Lesson.status == "scheduled", Lesson.starts_at > now
    ).order_by(Lesson.id).with_for_update()).all()
    for row in affected:
        start, end = scheduling.utc(row.starts_at), scheduling.utc(row.ends_at)
        context = SimpleNamespace(learner_id=row.learner_id, vehicle_type=vehicle.vehicle_type,
                                  prefers_female_instructor=False)
        pool = scheduling.resources(db, start, end, row.id)
        teachers, vehicles, busy = scheduling.choices(pool, context, start, end)
        replacement = None
        if not busy and row.instructor_id in teachers:
            replacement = db.scalar(select(Vehicle).where(
                Vehicle.id.in_(vehicles), Vehicle.status == "active", Vehicle.deleted_at.is_(None)
            ).order_by(Vehicle.id).with_for_update(skip_locked=True).limit(1))
        if replacement:
            row.vehicle_id = replacement.id
            attempt = db.scalar(select(LicenceTestAttempt).where(
                LicenceTestAttempt.lesson_id == row.id, LicenceTestAttempt.result == "pending"))
            if attempt:
                attempt.vehicle_id = replacement.id
        row.needs_attention = replacement is None
        row.version += 1
        db.flush()
        notify_learner(db, row.learner_id, f"{event.id}-{row.id}",
                       "vehicle_reassigned" if replacement else "needs_attention", row.id)
