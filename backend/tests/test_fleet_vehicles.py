from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Column, Integer, Table, create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import db
from app.modules.auth.models import User
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.scheduling import service
from app.modules.scheduling.models import Lesson


@pytest.fixture
def fleet(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", engine)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "0002_create_vehicles")
    with Session(engine) as session:
        yield session
    command.downgrade(config, "0001_enable_btree_gist")
    assert not inspect(engine).has_table("vehicles")
    engine.dispose()


@pytest.mark.parametrize("changes", [
    {"registration_number": "mh 12-ab 1234"},
    {"registration_number": " - "},
    {"vehicle_type": "truck"},
    {"status": "unknown"},
])
def test_vehicle_constraints(fleet, changes):
    fleet.add(Vehicle(registration_number="MH12AB1234", vehicle_type="car"))
    fleet.flush()
    fields = {"registration_number": "MH12AB1235", "vehicle_type": "car"}
    fleet.add(Vehicle(**(fields | changes)))
    with pytest.raises(IntegrityError):
        fleet.flush()
