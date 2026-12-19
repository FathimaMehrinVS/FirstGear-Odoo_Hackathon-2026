from datetime import datetime, timedelta

import pytest

import app.models  # Register relationships before exercising the instructor ORM.
from app.core.errors import AppError
from app.modules.instructors import service
from app.modules.scheduling.models import Lesson
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor
from app.modules.instructors.service import LOCAL


def test_instructor_can_edit_only_own_availability(client, auth_headers):
    headers = auth_headers("instructor")
    response = client.get("/v1/instructors/me/availability", headers=headers)
    assert response.status_code == 200
    assert response.json()["version"] == 0
    body = {"version": 0, "weekly": [{"weekday": 1,
            "windows": [{"start": "08:00", "end": "12:00"}],
            "breaks": [{"start": "10:00", "end": "10:15"}]}], "overrides": []}
    response = client.put("/v1/instructors/me/availability", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["version"] == 1
    assert client.put("/v1/instructors/me/availability", headers=headers, json=body).status_code == 409


@pytest.mark.parametrize("windows,breaks", [
    ([{"start": "08:00", "end": "10:00"}, {"start": "09:00", "end": "11:00"}], []),
    ([{"start": "08:00", "end": "10:00"}], [{"start": "09:00", "end": "09:30"},
                                                   {"start": "09:15", "end": "09:45"}]),
    ([{"start": "08:00", "end": "10:00"}], [{"start": "07:00", "end": "07:30"}]),
    ([{"start": "05:00", "end": "10:00"}], []),
])
def test_availability_rejects_invalid_ranges(client, auth_headers, windows, breaks):
    body = {"version": 0, "weekly": [{"weekday": 1, "windows": windows, "breaks": breaks}], "overrides": []}
    response = client.put("/v1/instructors/me/availability", headers=auth_headers("instructor"), json=body)
    assert response.status_code == 422


def test_availability_edits_cannot_exclude_booked_lesson(db, make_instructor, make_enrollment, make_vehicle, factory):
    teacher = make_instructor()
    enrollment = make_enrollment()
    vehicle = make_vehicle()
    actor = db.get(User, teacher.user_id)
    future = datetime(2035, 1, 2, 7, tzinfo=LOCAL) + timedelta(days=7)
    factory(Lesson, learner_id=enrollment.learner_id, enrollment_id=enrollment.id,
            instructor_id=teacher.id, vehicle_id=vehicle.id,
            starts_at=future, ends_at=future + timedelta(minutes=45), lesson_type="course",
            status="scheduled", created_by=actor.id, idempotency_key="availability-reservation")
    with pytest.raises(AppError) as exc:
        service.set_windows(db, actor, [{"weekday": future.weekday(), "windows": [], "breaks": []}], [], 0)
    assert exc.value.status == 409
    assert exc.value.code == "BOOKING_CONFLICT"


def test_holiday_override_and_school_hour_boundaries(make_instructor):
    teacher = make_instructor(weekly_availability=[{"weekday": 1, "windows": [
        {"start": "06:00:00", "end": "20:00:00"}], "breaks": []}],
        availability_overrides=[{"date": "2035-01-02", "closed": True,
                                 "windows": [], "breaks": []}])
    holiday_start = datetime(2035, 1, 2, 8, tzinfo=LOCAL)
    assert not service.is_available(teacher, holiday_start, holiday_start + timedelta(minutes=45))
    teacher.availability_overrides = [{"date": "2035-01-02", "closed": False,
        "windows": [{"start": "09:00:00", "end": "10:00:00"}], "breaks": []}]
    open_start = datetime(2035, 1, 2, 9, tzinfo=LOCAL)
    assert service.is_available(teacher, open_start, open_start + timedelta(minutes=45))
    morning = datetime(2035, 1, 9, 6, tzinfo=LOCAL)
    evening = datetime(2035, 1, 9, 19, 15, tzinfo=LOCAL)
    assert service.is_available(teacher, morning, morning + timedelta(minutes=45))
    assert service.is_available(teacher, evening, evening + timedelta(minutes=45))
