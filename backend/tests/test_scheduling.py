from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import Column, Integer, Table, create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from app.core.db import Base
from app.core.errors import AppError
import app.models  # Register the complete shared mapper graph before ORM use.
from app.modules.auth.models import User
from app.modules.fleet.models import Vehicle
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
            for model in (User, Instructor, InstructorAbsence, Vehicle, Lesson, s.Skill, s.LessonSkillRating):
                model.__table__.create(engine)
            for sql in (
                "CREATE TABLE learners(id, user_id, prefers_female_instructor, deleted_at)",
                "INSERT INTO learners VALUES(1,20,1,NULL),(2,21,0,NULL)",
                "CREATE TABLE courses(id, lesson_minutes, vehicle_type, is_per_lesson)",
                "INSERT INTO courses VALUES(1,45,'car',0)",
                "CREATE TABLE enrollments(id, learner_id, course_id, lessons_total, status)",
                "INSERT INTO enrollments VALUES(1,1,1,2,'active'),(2,2,1,2,'active')",
                "INSERT INTO vehicles(id,registration_no,display_name,vehicle_type,status) VALUES(1,'TEST1','A','car','active'),(2,'TEST2','B','car','active')",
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


def test_allocator_obeys_weekly_window_and_break(db):
    first, second = db.get(Instructor, 1), db.get(Instructor, 2)
    first.weekly_availability = [{"weekday": 1, "windows": [
        {"start": "08:00:00", "end": "10:00:00"}], "breaks": [
        {"start": "08:30:00", "end": "09:00:00"}]}]
    second.weekly_availability = [{"weekday": 1, "windows": [], "breaks": []}]
    with pytest.raises(AppError) as exc:
        s.book_lesson(db, actor, Booking(starts_at=start, enrollment_id=1), "closed-window")
    assert exc.value.code == "NO_RESOURCE_AVAILABLE"
    with pytest.raises(AppError) as exc:
        s.book_lesson(db, actor, Booking(starts_at=start.replace(hour=8, minute=15),
                                         instructor_id=1, vehicle_id=1, enrollment_id=1), "break-window")
    assert exc.value.code == "OUTSIDE_SHIFT"


def test_allocator_uses_preferences_then_stable_ties(db, monkeypatch):
    from app.modules.scheduling.router import Booking
    monkeypatch.setattr(s, "billing", Mock())

    preferred = s.book_lesson(
        db, actor, Booking(starts_at=start, enrollment_id=1, preferred_instructor_ids=[2]), "preferred")
    assert preferred.instructor_id == 2 and preferred.vehicle_id == 1

    db.add(InstructorAbsence(instructor_id=2, starts_at=s.utc(start + timedelta(minutes=90)),
                             ends_at=s.utc(start + timedelta(minutes=135))))
    db.execute(text("UPDATE learners SET prefers_female_instructor=0 WHERE id=1"))
    db.flush()
    fallback = s.book_lesson(
        db, actor, Booking(starts_at=start + timedelta(minutes=90), enrollment_id=1,
                           preferred_instructor_ids=[2]), "fallback")
    tied = s.book_lesson(
        db, actor, Booking(starts_at=start + timedelta(minutes=135), enrollment_id=1), "stable-tie")
    assert fallback.instructor_id == 1
    assert tied.instructor_id == 1
@pytest.mark.parametrize("minutes,remaining", [(179, 1), (180, 2), (181, 2)])
def test_cancel(db, minutes, remaining):
    row = s.book_lesson(db, actor, slot(), "first")
    s.cancel_lesson(db, actor, row.id, None, start - timedelta(minutes=minutes))
    assert s.balance(db, s.enrollment(db, actor, 1))["remaining"] == remaining
    assert s.book_lesson(db, actor, slot(), "replacement").id != row.id


def test_wrong_instructor_cannot_cancel_lesson(db):
    row = s.book_lesson(db, actor, slot(), "wrong-instructor-cancel")
    wrong_instructor = db.get(User, 2)

    with pytest.raises(AppError) as error:
        s.cancel_lesson(db, wrong_instructor, row.id, "Not assigned", start)

    assert error.value.status == 403
    assert row.status == "scheduled"


def test_wrong_instructor_cannot_complete_lesson(db):
    from app.modules.scheduling.router import Completion

    row = s.book_lesson(db, actor, slot(), "wrong-instructor-complete")
    wrong_instructor = db.get(User, 2)

    with pytest.raises(AppError) as error:
        s.finish(db, wrong_instructor, row.id, Completion(ratings={1: 4}), start)

    assert error.value.status == 403
    assert row.status == "scheduled"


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
    assert s.add_absence(db, actor, 1, start, end)["reassigned"] == [row.id]
    assert row.instructor_id == 2
    assert s.add_absence(db, actor, 2, start, end)["needs_attention"] == [row.id]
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
    own_schedule = chat(Question(message="My upcoming classes"), a, db)["answer"]
    assert "Your upcoming classes" in own_schedule and "Driving lesson" in own_schedule
    assert "no upcoming lessons booked" in chat(Question(message="My upcoming classes"), b, db)["answer"].lower()
    assigned = chat(Question(message="My next lesson"), db.get(User, 1), db)["answer"]
    unassigned = chat(Question(message="My next lesson for learner 20"), db.get(User, 2), db)["answer"]
    assert "Your next lesson starts" in assigned
    assert unassigned == "No upcoming lessons."
@pytest.mark.parametrize("condition,code", [
    ("in_service", "VEHICLE_UNAVAILABLE"), ("breakdown", "VEHICLE_UNAVAILABLE"),
    ("retired", "VEHICLE_UNAVAILABLE"), ("deleted", "VEHICLE_UNAVAILABLE"),
    ("scooter", "VEHICLE_TYPE_MISMATCH"), ("unqualified", "INVALID_INSTRUCTOR"),
    ("inactive", "INVALID_INSTRUCTOR"), ("absent", "INSTRUCTOR_BUSY"),
    ("past", "OUTSIDE_HOURS"),
])
def test_rejected_booking_does_not_write(db, condition, code):
    vehicle = db.get(Vehicle, 1)
    teacher = db.get(Instructor, 1)
    request = slot()
    if condition == "deleted":
        vehicle.deleted_at = start
    elif condition == "scooter":
        vehicle.vehicle_type = condition
    elif condition == "unqualified":
        teacher.can_teach_car = False
    elif condition == "inactive":
        teacher.is_active = False
    elif condition == "absent":
        s.add_absence(db, actor, 1, start, start + timedelta(hours=1))
    elif condition == "past":
        request.starts_at = start.replace(year=2020)
    else:
        vehicle.status = condition
    db.flush()
    with pytest.raises(AppError) as error:
        s.book_lesson(db, actor, request, "invalid")
    assert error.value.code == code
    assert not db.query(Lesson).count()


def test_progress_requires_assignment_and_matching_skill(db):
    from app.modules.scheduling.router import Completion
    row = s.book_lesson(db, actor, slot(), "first")
    db.add(s.Skill(id=1, code="balance", name="Balance", vehicle_type="scooter"))
    with pytest.raises(AppError) as wrong:
        s.finish(db, db.get(User, 1), row.id, Completion(ratings={1: 3}), start)
    assert wrong.value.code == "INVALID_SKILL"
    with pytest.raises(AppError) as denied:
        s.get_progress(db, db.get(User, 2), 1)
    assert denied.value.status == 404
    assert s.get_progress(db, db.get(User, 1), 1) == []


def test_move_conflict_and_repeated_cancel(db):
    from app.modules.scheduling.router import Move
    first = s.book_lesson(db, actor, slot(), "first")
    second = s.book_lesson(db, actor, slot(60), "second")
    with pytest.raises(AppError) as clash:
        s.reschedule_lesson(db, actor, second.id, Move(**slot().model_dump(), version=1))
    assert clash.value.status == 409 and second.version == 1
    s.cancel_lesson(db, actor, first.id, None)
    with pytest.raises(AppError) as repeat:
        s.cancel_lesson(db, actor, first.id, None)
    assert repeat.value.code == "INVALID_TRANSITION"
    assert s.balance(db, s.enrollment(db, actor, 1))["remaining"] == 1


def test_charge_failure_rolls_back(db, monkeypatch):
    db.execute(text("UPDATE enrollments SET lessons_total=0"))
    db.commit()
    monkeypatch.setattr(s, "billing", Mock(side_effect=RuntimeError("billing failed")))
    with pytest.raises(RuntimeError), db.begin():
        s.book_lesson(db, actor, slot(), "failed-charge")
    assert db.query(Lesson).count() == 0


@pytest.mark.parametrize("shift,hour", [("morning", 7), ("evening", 15), ("both", 19)])
def test_shift_and_personal_dashboards(db, shift, hour):
    db.get(Instructor, 1).shift = shift
    row = s.book_lesson(db, actor, slot((hour - 7) * 60), "shift")
    assert row.ends_at - row.starts_at == timedelta(minutes=45)
    assert s.lessons(db, db.get(User, 1), start.date())[0]["id"] == row.id
    assert s.lessons(db, User(role="learner", id=20))[0]["id"] == row.id
    assert not s.lessons(db, db.get(User, 2))


def test_reassignment_preserves_feedback_and_completed_hours(db):
    from app.modules.scheduling.router import Completion

    db.add(s.Skill(id=1, name="Parking", code="P", vehicle_type="car"))
    first = s.book_lesson(db, actor, slot(), "completed")
    second = s.book_lesson(db, actor, slot(45), "upcoming")
    end = start + timedelta(minutes=90)
    feedback = Completion(ratings={1: 5}, remarks="Good control")
    teacher = db.get(User, 1)
    s.finish(db, teacher, first.id, feedback, end)
    with pytest.raises(AppError) as exc:
        s.finish(db, teacher, first.id, feedback, end)
    assert exc.value.status == 409
    assert s.add_absence(db, actor, 1, start, end)["reassigned"] == [second.id]
    db.flush()
    assert (first.instructor_id, second.instructor_id) == (1, 2)
    assert s.get_progress(db, actor, 1)[0]["remarks"] == "Good control"
    assert s.get_lesson_stats(db, start, end) == {"instructor_hours": {1: 0.75}}
