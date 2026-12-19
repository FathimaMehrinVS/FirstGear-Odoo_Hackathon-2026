"""Run with python -m tests.training_postgres on a disposable local cluster only."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.db import engine, get_db
from app.core.security import create_access_token
from app.main import create_app
from app.models import metadata
from app.modules.auth.models import User
from app.modules.crm.models import Course
from app.modules.enrollment.models import Enrollment
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor
from app.modules.instructors.service import LOCAL
from app.modules.learners.models import Learner
from app.modules.scheduling.models import Lesson
from scripts import seed_front_office, seed_training


def run():
    required_port = int(os.environ.get("FIRSTGEAR_TEST_POSTGRES_PORT", "55483"))
    if (engine.url.host != "127.0.0.1" or engine.url.port != required_port
            or os.environ.get("APP_ENV") != "test" or engine.dialect.name != "postgresql"):
        raise RuntimeError("Requires APP_ENV=test and an isolated PostgreSQL cluster on 127.0.0.1 at FIRSTGEAR_TEST_POSTGRES_PORT")
    name = "training_" + token_hex(8)
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {name}"))
    local = create_engine(engine.url, connect_args={"options": f"-csearch_path={name},public"},
                          hide_parameters=True)
    # Force all tables into the fresh schema even if the public schema has tables.
    metadata.create_all(local, checkfirst=False)
    with Session(local, expire_on_commit=False) as db:
        assert len(db.scalars(text("SELECT conname FROM pg_constraint "
                                   "WHERE conrelid='lessons'::regclass AND contype='x'")).all()) == 3
        for _ in range(2):
            seed_training.seed_master(db)
            seed_front_office.seed_master(db)
            seed_front_office.seed_history(db)
            db.commit()
            counts = [db.scalar(text("SELECT count(*) FROM " + table)) for table in
                      ("courses", "instructors", "skills", "learners", "enrollments", "invoices", "payments")]
            assert counts == [4, 10, 10, 4, 3, 3, 1], counts
        course = db.scalar(select(Course).where(Course.code == "CAR_LEARNER"))
        staff = User(role="staff", full_name="Demo", email="staff@example.test", password_hash="-")
        db.add(staff)
        teachers = db.scalars(select(Instructor.id).where(Instructor.shift == "both").order_by(Instructor.id)).all()
        cars, enrollments = [], []
        for n in (1, 2):
            car = Vehicle(registration_no=f"TEST{n}", display_name=f"Car {n}", vehicle_type="car")
            learner = Learner(full_name=f"Test {n}", phone=f"800000000{n}", status="active")
            db.add_all([car, learner])
            db.flush()
            enr = Enrollment(learner_id=learner.id, course_id=course.id, lessons_total=20,
                             price_snapshot=course.price)
            db.add(enr)
            db.flush()
            cars.append(car.id)
            enrollments.append(enr.id)
        db.commit()
        token = create_access_token(staff.id, staff.password_hash)

    app = create_app()

    def isolated():
        with Session(local, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = isolated
    start = datetime.now(LOCAL).replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=2)
    for day, (expected, pair) in enumerate([
        ("VEHICLE_BUSY", (1, 1, 0)), ("INSTRUCTOR_BUSY", (1, 0, 1)),
        ("LEARNER_BUSY", (0, 1, 1)),
    ]):
        at = start + timedelta(days=day)
        barrier = Barrier(2)

        def submit(index):
            e, i, v = pair if index else (0, 0, 0)
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post("/v1/lessons", headers={
                    "Authorization": "Bearer " + token, "Idempotency-Key": token_hex(16)},
                    json=dict(instructor_id=teachers[i], enrollment_id=enrollments[e],
                              vehicle_id=cars[v], starts_at=at.isoformat()))

        with ThreadPoolExecutor(2) as pool:
            responses = sorted(pool.map(submit, (0, 1)), key=lambda r: r.status_code)
        assert [r.status_code for r in responses] == [200, 409]
        assert responses[1].json()["code"] == expected
        with Session(local) as db:
            winner = db.scalars(select(Lesson).where(Lesson.starts_at == at)).one()
            adjacent = Lesson(learner_id=winner.learner_id, instructor_id=winner.instructor_id,
                              vehicle_id=winner.vehicle_id, enrollment_id=winner.enrollment_id,
                              lesson_type="course", starts_at=winner.ends_at,
                              ends_at=winner.ends_at + timedelta(minutes=45))
            db.add(adjacent)
            db.flush()
            # Prove database enforcement independently of the service checks.
            from sqlalchemy.exc import IntegrityError
            from pytest import raises
            for resource, key in (("vehicle", "vehicle_id"), ("learner", "learner_id"),
                                  ("instructor", "instructor_id")):
                other = db.scalar(select(Enrollment).where(
                    Enrollment.id.in_(enrollments), Enrollment.id != winner.enrollment_id))
                ids = dict(learner_id=other.learner_id,
                           instructor_id=next(i for i in teachers if i != winner.instructor_id),
                           vehicle_id=next(v for v in cars if v != winner.vehicle_id))
                ids[key] = getattr(winner, key)
                with raises(IntegrityError) as rejected, db.begin_nested():
                    db.add(Lesson(**ids, lesson_type="trial", starts_at=at, ends_at=winner.ends_at))
                    db.flush()
                assert rejected.value.orig.diag.constraint_name == f"ex_{resource}_overlap"
            db.commit()
        print(expected, "200/409, one winner, adjacent accepted, exclusions enforced")

    # Race the shared replacement path for one lesson affected by a breakdown and leave.
    at = start + timedelta(days=5)
    with Session(local) as db:
        learner_id = db.scalar(select(Enrollment.learner_id).where(Enrollment.id == enrollments[0]))
        lesson = Lesson(learner_id=learner_id, enrollment_id=enrollments[0],
                        instructor_id=teachers[0], vehicle_id=cars[0], lesson_type="course",
                        starts_at=at, ends_at=at + timedelta(minutes=45), created_by=staff.id)
        db.add(lesson)
        db.commit()
        lesson_id, teacher_id, vehicle_id = lesson.id, teachers[0], cars[0]
    barrier = Barrier(2)

    def recover(action):
        with TestClient(app) as client:
            barrier.wait(timeout=10)
            if action == "absence":
                return client.post(f"/v1/instructors/{teacher_id}/absences",
                    headers={"Authorization": "Bearer " + token},
                    json={"starts_at": at.isoformat(),
                          "ends_at": (at + timedelta(minutes=45)).isoformat(), "reason": "Race check"})
            return client.patch(f"/v1/vehicles/{vehicle_id}/status",
                headers={"Authorization": "Bearer " + token}, json={"status": "breakdown"})

    with ThreadPoolExecutor(2) as pool:
        recovery_responses = list(pool.map(recover, ("absence", "breakdown")))
    assert all(response.status_code == 200 for response in recovery_responses), [r.text for r in recovery_responses]
    with Session(local) as db:
        recovered = db.get(Lesson, lesson_id)
        assert recovered.status == "scheduled" and not recovered.needs_attention
        assert recovered.instructor_id != teacher_id and recovered.vehicle_id != vehicle_id
    print("concurrent absence/breakdown recovery: one safe replacement, no unresolved lesson")
    local.dispose()


if __name__ == "__main__":
    run()
