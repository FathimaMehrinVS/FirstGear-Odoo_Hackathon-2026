import json
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.modules.fleet.models import Vehicle
from scripts.seed_fleet import seed_master


def test_fleet_seed_is_complete_and_idempotent():
    engine = create_engine("sqlite://")
    Vehicle.__table__.create(engine)
    try:
        with Session(engine) as db:
            seed_master(db)
            seed_master(db)
            rows = db.scalars(select(Vehicle).order_by(Vehicle.id)).all()
            assert len(rows) == 18
            assert sum(row.vehicle_type == "car" for row in rows) == 12
            assert sum(row.vehicle_type == "scooter" for row in rows) == 6
            assert rows[6].display_name == "Car 7"
    finally:
        engine.dispose()
