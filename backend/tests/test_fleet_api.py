from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.core.deps import get_current_user
from app.main import create_app
from app.modules.auth.models import User
from app.modules.fleet.models import Vehicle
from app.modules.fleet.router import LOCAL

URL = "/v1/vehicles"
CAR = {"registration_no": "mh 12-ab 1234", "vehicle_type": "car", "display_name": "Car 7"}
SLOT = {"vehicle_type": "car", "start": "2030-01-01T07:00:00+05:30",
        "end": "2030-01-01T07:45:00+05:30"}


@pytest.fixture
def api():
    app = create_app()
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Vehicle.__table__.create(engine)
    actor = User(role="owner")

    def session():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as client:
        assert client.get(URL).status_code == 401
        app.dependency_overrides[get_current_user] = lambda: actor
        yield client, actor, engine
    engine.dispose()


def test_vehicle_lifecycle(api):
    client, actor, engine = api
    created = client.post(URL, json=CAR)
    assert created.status_code == 201
    assert created.json()["registration_no"] == "MH12AB1234"
    assert client.post(URL, json=dict(CAR, registration_no="MH12AB1234")).status_code == 409
    url = URL + "/1"
    assert client.get(url).json() == created.json()
    assert client.patch(url, json={"vehicle_type": "scooter"}).json()["vehicle_type"] == "scooter"
    assert client.patch(url, json={"registration_no": "MH12XY8888"}).status_code == 200
    assert client.post(URL, json=CAR).status_code == 201
    assert client.get(URL, params={"page_size": 1, "page": 2}).json()["items"][0]["id"] == 2
    actor.role = "staff"
    assert client.post(URL, json=dict(CAR, registration_no="MH12XY2222")).status_code == 403
    assert client.patch(url, json={"display_name": "Scooter 2"}).status_code == 403
    assert client.delete(url).status_code == 403
    assert client.patch(url + "/status", json={"status": "in_service"}).status_code == 403
    assert client.get(url).status_code == 200
    result = client.get(URL, params={"status": "in_service", "vehicle_type": "scooter"}).json()
    assert result["total"] == 0
    actor.role = "owner"
    assert client.patch(url + "/status", json={"status": "in_service"}).status_code == 200
    actor.role = "learner"
    assert client.get(URL).status_code == 403
    assert client.get(URL + "/availability", params=SLOT).status_code == 403
    actor.role = "owner"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == client.delete(url).status_code == 404
    assert client.get(URL).json()["total"] == 1
    with Session(engine) as db:
        assert db.get(Vehicle, 1).deleted_at is not None


def test_invalid_inputs_and_missing_schedule(api):
    client, _, _ = api
    for plate in (" - ", "A" * 16, "ABC!", 123):
        assert client.post(URL, json=dict(CAR, registration_no=plate)).status_code == 422
    for patch in ({}, {"vehicle_type": None}, {"status": "maintenance"}, {"deleted_at": None},
                  {"odometer_km": -1}, {"display_name": "  "}, {"is_dual_control": None}):
        assert client.patch(URL + "/1", json=patch).status_code == 422
    url = URL + "/availability"
    assert client.get(url, params=SLOT).status_code == 503
    for start in (SLOT["end"], "2030-01-01T07:00:00"):
        assert client.get(url, params=dict(SLOT, start=start)).status_code == 422


def test_availability_and_assigned_vehicle_guards(api):
    client, actor, engine = api
    for i, status in enumerate(("active", "active", "in_service", "breakdown", "retired", "active")):
        assert client.post(URL, json=dict(CAR, registration_no=f"MH12AC100{i}",
                                          status=status)).status_code == 201
    client.delete(URL + "/6")
    client.post(URL, json=dict(CAR, vehicle_type="scooter"))
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE lessons(id, vehicle_id, starts_at, ends_at, status)"))
        conn.execute(text("""INSERT INTO lessons VALUES
            (7,1,'2030-01-01 01:30:00.000000','2030-01-01 02:15:00.000000','scheduled'),
            (8,2,'2030-01-01 01:30:00.000000','2030-01-01 02:15:00.000000','cancelled')"""))
    url = URL + "/1"
    assert client.delete(url).status_code == 409
    assert client.patch(url, json={"vehicle_type": "scooter"}).status_code == 409
    assert client.patch(url + "/status", json={"status": "retired"}).status_code == 409
    assert client.patch(url, json={"status": "retired"}).status_code == 409
    actor.role = "staff"

    def free(**params):
        response = client.get(URL + "/availability", params=SLOT | params)
        assert response.status_code == 200
        return [item["id"] for item in response.json()]

    assert free() == [2]
    assert free(exclude_lesson_id=7) == [1, 2]
    assert free(start=SLOT["end"], end="2030-01-01T08:30:00+05:30") == [1, 2]
    with engine.begin() as conn:
        conn.execute(text("UPDATE lessons SET status='completed' WHERE id=8"))
    assert free() == []
    assert client.patch(url + "/status", json={"status": "breakdown"}).status_code == 403
    actor.role = "owner"
    assert client.patch(url + "/status", json={"status": "breakdown"}).status_code == 200
    assert free(exclude_lesson_id=7) == []


def test_paper_and_service_flags(api):
    client, actor, _ = api
    today = datetime.now(LOCAL).date()

    def due(days):
        return (today + timedelta(days=days)).isoformat()

    data = dict(CAR, model="Polo", odometer_km=12000, is_dual_control=True,
                insurance_expires_on=due(7), puc_expires_on=due(8),
                fitness_expires_on=due(14), next_service_due_on=due(15))
    assert client.post(URL, json=data).status_code == 201
    row = client.get(URL).json()["items"][0]
    assert row["model"] == "Polo" and row["is_dual_control"] and row["odometer_km"] == 12000
    assert row["due_flags"] == {
        "insurance_expires_on": "red", "puc_expires_on": "amber",
        "fitness_expires_on": "amber", "next_service_due_on": "green",
    }
    updated = client.patch(URL + "/1", json={
        "status": "in_service", "insurance_expires_on": None, "puc_expires_on": due(-1)
    }).json()
    assert updated["status"] == "in_service"
    assert updated["due_flags"]["insurance_expires_on"] is None
    assert updated["due_flags"]["puc_expires_on"] == "red"
    actor.role = "staff"
    assert client.post(URL, json=dict(data, registration_no="MH12AA9988")).status_code == 403
    assert client.patch(URL + "/1", json={"status": "active"}).status_code == 403
    actor.role = "instructor"
    assert client.post(URL, json=data).status_code == 403
    assert client.patch(URL + "/1", json={"status": "active"}).status_code == 403
