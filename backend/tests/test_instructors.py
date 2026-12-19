from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.core.deps import get_current_user
from app.main import create_app
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.instructors.service import LOCAL, on_shift


def test_shift_edges():
    noon = datetime(2026, 12, 19, 12, tzinfo=LOCAL)
    boundary = noon.replace(hour=13)
    assert on_shift("morning", noon, boundary)
    assert not on_shift("morning", noon, boundary.replace(minute=1))
    assert on_shift("evening", boundary, noon.replace(hour=20))
    assert not on_shift("both", noon, noon.replace(day=20))


def test_roster():
    app = create_app()
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    for model in (User, Instructor, InstructorAbsence):
        model.__table__.create(engine)
    with Session(engine, expire_on_commit=False) as db:
        db.add(User(id=7, full_name="Alex", email="a@example.com", role="instructor", password_hash="-"))
        db.commit()
        actor = User(role="owner")
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user] = lambda: actor
        client = TestClient(app)
        url = "/v1/instructors"
        assert client.get(url + "/unassigned").json() == [{"id": 7, "full_name": "Alex"}]
        data = dict(user_id=7, gender="other", shift="both", hourly_rate=125)
        assert client.post(url, json=data).status_code == 201
        assert client.get(url + "/unassigned").json() == []
        actor.role = "staff"
        assert client.get(url + "/unassigned").status_code == 403
        assert client.post(url, json=data).status_code == 403
        row = client.get(url).json()[0]
        assert row["full_name"] == "Alex" and "hourly_rate" not in row
        actor.role = "learner"
        assert client.get(url).status_code == 403
