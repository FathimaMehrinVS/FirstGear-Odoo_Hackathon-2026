"""Shared fixtures use only an in-memory database, including API commits."""
from datetime import date
from itertools import count
import os
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ["AI_ENABLED"] = "false"  # Unit tests never transmit questions to a provider.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", secrets.token_hex(32))


@compiles(JSONB, "sqlite")
def sqlite_json(element, compiler, **kw):
    return "JSON"


@pytest.fixture(scope="session")
def test_engine():
    from app.models import metadata

    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    numbers = count(1)

    @event.listens_for(engine, "connect")
    def configure(connection, record):
        connection.isolation_level = None
        connection.execute("PRAGMA foreign_keys=ON")
        connection.create_function("nextval", 1, lambda name: next(numbers))

    @event.listens_for(engine, "begin")
    def begin(connection):
        connection.exec_driver_sql("BEGIN")

    metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine):
    with test_engine.connect() as conn:
        outer = conn.begin()
        try:
            with Session(conn, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
                yield session
        finally:
            outer.rollback()


@pytest.fixture
def client(db):
    from app.core.db import get_db
    from app.main import create_app

    def override():
        try:
            yield db
        except Exception:
            db.rollback()
            raise

    app = create_app()
    app.dependency_overrides[get_db] = override
    with TestClient(app) as http:
        yield http


@pytest.fixture
def factory(db):
    def create(model, **values):
        row = model(**values)
        db.add(row)
        db.flush()
        return row
    return create


@pytest.fixture
def make_learner(factory):
    from app.modules.learners.models import Learner
    ids = count(1)

    def make(**values):
        defaults = dict(full_name="Test Learner", phone=f"900000{next(ids):04}",
                        date_of_birth=date(2000, 1, 1), status="active")
        return factory(Learner, **(defaults | values))
    return make


@pytest.fixture
def make_enrollment(factory, make_learner):
    from app.modules.crm.models import Course
    from app.modules.enrollment.models import Enrollment
    ids = count(1)

    def make(learner=None, course=None, **values):
        learner = learner or make_learner()
        course = course or factory(Course, code=f"TEST{next(ids)}", name="Car", vehicle_type="car",
                                   price=7500, lesson_minutes=45, lesson_count=20)
        defaults = dict(learner_id=learner.id, course_id=course.id, lessons_total=course.lesson_count,
                        price_snapshot=course.price)
        return factory(Enrollment, **(defaults | values))
    return make


@pytest.fixture
def make_vehicle(factory):
    from app.modules.fleet.models import Vehicle
    ids = count(1)

    def make(**values):
        n = next(ids)
        defaults = dict(registration_no=f"MH12TS{n:04}", display_name=f"Test {n}", vehicle_type="car")
        return factory(Vehicle, **(defaults | values))
    return make


@pytest.fixture
def make_user(factory):
    from app.modules.auth.models import User
    ids = count(1)

    def make(role):
        return factory(User, full_name=role, email=f"user{next(ids)}@example.test",
                       role=role, password_hash="-")
    return make


@pytest.fixture
def make_instructor(factory, make_user):
    from app.modules.instructors.models import Instructor

    def make(**values):
        if "user_id" not in values:
            values["user_id"] = make_user("instructor").id
        return factory(Instructor, **(dict(gender="female", shift="both", hourly_rate=250) | values))
    return make


@pytest.fixture
def auth_headers(make_user, make_instructor, make_learner):
    from app.core.security import create_access_token
    accounts = {}

    def headers(role):
        if role not in accounts:
            user = make_user(role)
            if role == "learner":
                make_learner(user_id=user.id)
            elif role == "instructor":
                make_instructor(user_id=user.id)
            accounts[role] = (user.id, user.password_hash)
        return {"Authorization": f"Bearer {create_access_token(*accounts[role])}"}
    return headers
