"""Fleet adapter for shared scheduling recovery."""
from datetime import datetime, timezone
from sqlalchemy import inspect
from .models import VehicleEvent


def change_availability(db, vehicle, status):
    from app.modules.scheduling import service as scheduling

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
    return scheduling.reassign(db, "vehicle", vehicle.id, now, event_id=event.id)
