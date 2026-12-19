import pytest
from datetime import datetime, timedelta, timezone

from app.core.errors import AppError
from app.modules.crm.models import Course, Enquiry
from app.modules.crm.service import update_enquiry
from app.modules.scheduling.models import Lesson


@pytest.fixture
def enquiry(factory):
    return factory(
        Enquiry,
        full_name="Jamie Learner",
        phone="9876543210",
        source="call",
        status="new",
    )


def test_contact_and_follow_up_fields_can_be_updated(client, db, auth_headers, enquiry):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={
            "full_name": "Jamie Patel",
            "phone": "9876543211",
            "notes": "Called and discussed car lessons",
            "follow_up_on": "2027-01-15",
            "status": "contacted",
        },
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Jamie Patel"
    assert response.json()["phone"] == "9876543211"
    assert response.json()["status"] == "contacted"
    assert response.json()["follow_up_on"] == "2027-01-15"


@pytest.mark.parametrize("status", ["trial_scheduled", "trial_done", "converted"])
def test_staff_cannot_advance_trial_or_conversion_status(client, auth_headers, enquiry, status):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={"status": status},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_TRANSITION"


def test_staff_cannot_mark_lost_without_a_reason(client, auth_headers, enquiry):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={"status": "lost"},
    )
    assert response.status_code == 422


def test_staff_can_mark_lost_with_a_reason(client, auth_headers, enquiry):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={"status": "lost", "lost_reason": "Learner chose another school"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "lost"


def test_unknown_fields_are_rejected(client, auth_headers, enquiry):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={"learner_id": 99, "status": "trial_done"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("field,value", [
    ("course_id", 12), ("pickup_address", "New address"),
    ("wants_trial", True), ("has_learner_licence", True),
])
def test_enquiry_patch_rejects_fields_outside_contact_follow_up_and_lost(client, auth_headers, enquiry, field, value):
    response = client.patch(
        f"/v1/enquiries/{enquiry.id}",
        headers=auth_headers("staff"),
        json={field: value},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("trial_status", [None, "scheduled", "cancelled", "no_show"])
def test_conversion_requires_a_completed_linked_trial(
    db, factory, make_learner, make_instructor, make_user, enquiry, trial_status,
):
    from app.modules.crm.schemas import ConvertRequest
    from app.modules.crm.service import convert_enquiry

    learner = make_learner(status="prospect")
    course = factory(Course, code="TRIAL_CONVERT", name="Car", vehicle_type="car",
                     price=7500, lesson_minutes=45, lesson_count=20)
    enquiry.course_id = course.id
    enquiry.learner_id = learner.id
    enquiry.status = "trial_done"
    if trial_status is not None:
        instructor = make_instructor()
        starts_at = datetime.now(timezone.utc) + timedelta(days=1)
        factory(
            Lesson,
            learner_id=learner.id,
            instructor_id=instructor.id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=30),
            lesson_type="trial",
            status=trial_status,
            idempotency_key=f"trial-enquiry-{enquiry.id}",
        )
    db.flush()

    with pytest.raises(AppError) as error:
        convert_enquiry(db, enquiry.id, ConvertRequest(), make_user("staff"))
    assert error.value.status == 409
    assert error.value.code == "INVALID_TRANSITION"


def test_service_rejects_forged_trial_completion(db, enquiry):
    with pytest.raises(AppError) as error:
        update_enquiry(db, enquiry.id, {"status": "trial_done"})
    assert error.value.status == 409
    assert error.value.code == "INVALID_TRANSITION"
