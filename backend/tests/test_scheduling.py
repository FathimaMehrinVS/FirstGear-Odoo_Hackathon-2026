from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import Column, Integer, Table, create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from app.core.db import Base
from app.core.errors import AppError
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.instructors.service import LOCAL
from app.modules.scheduling import service as s
from app.modules.scheduling.models import Lesson
from app.modules.scheduling.router import Booking

actor = User(id=11, role="staff")
start = datetime(2035, 1, 2, 7, tzinfo=LOCAL)


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    placeholders = [Table(name, Base.metadata, Column("id", Integer, primary_key=True))
                    for name in ("learners", "vehicles", "enrollments") if name not in Base.metadata.tables]
    try:
        with Session(engine, expire_on_commit=False) as session:
            for model in (User, Instructor, InstructorAbsence, Lesson, s.Skill, s.LessonSkillRating):
                model.__table__.create(engine)
            for sql in (
                "CREATE TABLE learners(id, user_id, prefers_female_instructor)",
                "INSERT INTO learners VALUES(1,20,1),(2,21,0)",
                "CREATE TABLE courses(id, lesson_minutes, vehicle_type, is_per_lesson)",
                "INSERT INTO courses VALUES(1,45,'car',0)",
                "CREATE TABLE enrollments(id, learner_id, course_id, lessons_total, status)",
                "INSERT INTO enrollments VALUES(1,1,1,2,'active'),(2,2,1,2,'active')",
                "CREATE TABLE vehicles(id, vehicle_type, status, deleted_at)",
                "INSERT INTO vehicles VALUES(1,'car','active',NULL),(2,'car','active',NULL)",
            ):
                session.execute(text(sql))
            for i in (1, 2):
                session.add(User(id=i, role="instructor", full_name="Test", email=str(i), password_hash="-"))
                session.add(Instructor(id=i, user_id=i, shift="morning", hourly_rate=5,
                                       gender="female" if i == 2 else "male"))
            session.commit()
            yield session
    finally:
        for table in placeholders:
            Base.metadata.remove(table)


def slot(minutes=0, teacher=1, car=1, eid=1):
    return Booking(starts_at=start + timedelta(minutes=minutes), instructor_id=teacher,
                   vehicle_id=car, enrollment_id=eid)


def test_grid_and_postgres_constraints(db):
    ddl = str(CreateTable(Lesson.__table__).compile(dialect=postgresql.dialect()))
    assert ddl.count("EXCLUDE USING gist") == 3
    grid = s.get_availability(db, actor, 1, start.date())
    assert grid[0]["instructor_ids"] == [2, 1]
    assert grid[-1]["starts_at"].hour == 12
    with pytest.raises(AppError) as exc:
        s.enrollment(db, User(role="learner", id=21), 1)
    assert exc.value.status == 404


@pytest.mark.parametrize("req,code", [
    (slot(30, 2, 1, 2), "VEHICLE_BUSY"), (slot(30, 1, 2, 2), "INSTRUCTOR_BUSY"),
    (slot(30, 2, 2), "LEARNER_BUSY"), (slot(-75), "OUTSIDE_HOURS"),
    (slot(360), "OUTSIDE_SHIFT")])
def test_conflict(db, req, code):
    s.book_lesson(db, actor, slot(), "first")
    with pytest.raises(AppError) as exc:
        s.book_lesson(db, actor, req, "second")
    assert exc.value.code == code


def test_replay_and_extra(db, monkeypatch):
    charge = Mock()
    monkeypatch.setattr(s, "billing", charge)
    first = s.book_lesson(db, actor, slot(), "first")
    assert s.book_lesson(db, actor, slot(), "first").id == first.id
    s.book_lesson(db, actor, slot(45), "second")
    assert s.book_lesson(db, actor, slot(90), "third").lesson_type == "extra"
    charge.assert_called_once()
@pytest.mark.parametrize("minutes,remaining", [(179, 1), (180, 2), (181, 2)])
def test_cancel(db, minutes, remaining):
    row = s.book_lesson(db, actor, slot(), "first")
    s.cancel_lesson(db, actor, row.id, None, start - timedelta(minutes=minutes))
    assert s.balance(db, s.enrollment(db, actor, 1))["remaining"] == remaining
    assert s.book_lesson(db, actor, slot(), "replacement").id != row.id


def test_move_and_privacy(db):
    from app.modules.scheduling.router import Move
    row = s.book_lesson(db, actor, slot(), "first")
    move = Move(**slot(15).model_dump(), version=1)
    assert s.reschedule_lesson(db, actor, row.id, move).version == 2
    with pytest.raises(AppError) as exc:
        s.reschedule_lesson(db, actor, row.id, move)
    assert exc.value.code == "STALE_VERSION"
    assert not s.lessons(db, User(id=21, role="learner"))
    assert len(s.lessons(db, User(id=20, role="learner"))) == 1
def test_progress(db):
    from app.modules.scheduling.router import Completion
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Completion(ratings={1: 6})
    db.add(s.Skill(id=1, name="Parking", code="P", vehicle_type="car"))
    for n in (1, 2):
        row = s.book_lesson(db, actor, slot(n * 45), str(n))
        body = Completion(ratings={1: n}, remarks="Parking")
        with pytest.raises(AppError) as exc:
            s.finish(db, db.get(User, 2), row.id, body, start + timedelta(days=1))
        assert exc.value.status == 403
        s.finish(db, db.get(User, 1), row.id, body, start + timedelta(days=1))
    result = s.get_progress(db, actor, 1)[0]
    assert (result["rating"], result["trend"]) == (2, 1)
    with pytest.raises(AppError):
        s.get_progress(db, User(role="learner", id=21), 1)
def test_absence(db):
    row = s.book_lesson(db, actor, slot(), "first")
    s.book_lesson(db, actor, slot(45), "next")
    end = start + timedelta(minutes=45)
    assert s.add_absence(db, 1, start, end)["reassigned"] == [row.id]
    assert row.instructor_id == 2
    assert s.add_absence(db, 2, start, end)["needs_attention"] == [row.id]
    assert row.needs_attention
    assert not any(item["starts_at"] == start for item in s.get_availability(db, actor, 2, start.date()))
def test_assistant_isolation(db):
    from app.modules.assistant.router import Question, chat
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Question(message="x" * 501)
    s.book_lesson(db, actor, slot(), "first")
    a, b = (User(id=i, role="learner") for i in (20, 21))
    assert "1 lessons left" in chat(Question(message="lessons left"), a, db)["answer"]
    answer = chat(Question(message="lessons left for user 20"), b, db)["answer"]
    assert "Enrollment 2 has 2" in answer and "Enrollment 1" not in answer
    assert "No upcoming" in chat(Question(message="next lesson"), b, db)["answer"]
