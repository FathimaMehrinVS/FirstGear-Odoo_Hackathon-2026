from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Column, Integer, Table, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import db
from app.modules.auth.models import User
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.scheduling import service
from app.modules.scheduling.models import Lesson


def test_existing_vehicle_upgrade_and_rollback(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", engine)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "0002_create_vehicles")
    with engine.begin() as conn:
        conn.execute(text("""INSERT INTO vehicles (id, registration_number, vehicle_type, status)
                             VALUES (7, 'MH12AB1234567890', 'car', 'maintenance')"""))
    with pytest.raises(ValueError, match="longer than 15"):
        command.upgrade(config, "0003_vehicle_details")
    with engine.begin() as conn:
        assert conn.scalar(text("SELECT registration_number FROM vehicles")) == "MH12AB1234567890"
        conn.execute(text("UPDATE vehicles SET registration_number = 'MH12AB1234'"))
    command.upgrade(config, "0003_vehicle_details")
    with Session(engine) as session:
        car = session.get(Vehicle, 7)
        assert car.registration_no == car.display_name == "MH12AB1234"
        assert car.status == "in_service" and car.is_dual_control is False
    command.downgrade(config, "0002_create_vehicles")
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id, registration_number, status FROM vehicles")).one()
        assert tuple(row) == (7, "MH12AB1234", "maintenance")
    engine.dispose()


@pytest.fixture
def fleet(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", engine)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "0003_vehicle_details")
    with Session(engine) as session:
        yield session
    command.downgrade(config, "0001_enable_btree_gist")
    assert not inspect(engine).has_table("vehicles")
    engine.dispose()


@pytest.mark.parametrize("changes", [
    {"registration_no": "mh 12-ab 1234"},
    {"registration_no": " - "},
    {"vehicle_type": "truck"},
    {"status": "unknown"},
    {"odometer_km": -1},
    {"registration_no": "A" * 16},
])
def test_vehicle_constraints(fleet, changes):
    fleet.add(Vehicle(display_name="Test", registration_no="MH12AB1234", vehicle_type="car"))
    fleet.flush()
    fields = {"display_name": "Test", "registration_no": "MH12AB1235", "vehicle_type": "car"}
    fleet.add(Vehicle(**(fields | changes)))
    with pytest.raises(IntegrityError):
        fleet.flush()


def test_scheduling_uses_migrated_fleet(fleet):
    assert Lesson.vehicle_id.property.columns[0].references(Vehicle.__table__.c.id)
    # Resolve M1 foreign keys only while compiling the original M2 tables.
    schema = db.Base.metadata
    placeholders = [
        Table(name, schema, Column("id", Integer, primary_key=True))
        for name in ("learners", "enrollments") if name not in schema.tables
    ]
    try:
        for model in (User, Instructor, InstructorAbsence, Lesson):
            model.__table__.create(fleet.get_bind())
    finally:
        for table in placeholders:
            schema.remove(table)

    start = datetime(2035, 1, 2, 7, tzinfo=timezone.utc)
    end = start + timedelta(minutes=45)
    car = Vehicle(display_name="Test", registration_no="mh 12-ab 1234", vehicle_type="car")
    scooter = Vehicle(display_name="Test", registration_no="MH12AB1235", vehicle_type="scooter")
    fleet.add_all([car, scooter, Vehicle(display_name="Test", registration_no="MH12AB1236",
                                       vehicle_type="car", deleted_at=start)])
    for i, status in enumerate(("in_service", "breakdown", "retired")):
        fleet.add(Vehicle(display_name="Test", registration_no=f"MH12CD100{i}", vehicle_type="car", status=status))
    fleet.flush()
    assert car.registration_no == "MH12AB1234"
    assert car.status == "active" and car.created_at and car.updated_at

    def available(kind, at=start, exclude=None):
        until = at + timedelta(minutes=45)
        pool = service.resources(fleet, at, until, exclude)
        enrollment = SimpleNamespace(vehicle_type=kind, learner_id=2)
        return service.choices(pool, enrollment, at, until)[1]

    assert available("car") == [car.id]
    assert available("scooter") == [scooter.id]
    fleet.execute(Lesson.__table__.insert().values(
        id=1, vehicle_id=car.id, instructor_id=1, learner_id=1,
        starts_at=start, ends_at=end, lesson_type="course",
    ))
    assert available("car") == []
    assert available("car", exclude=1) == [car.id]
    assert available("car", at=end) == [car.id]
