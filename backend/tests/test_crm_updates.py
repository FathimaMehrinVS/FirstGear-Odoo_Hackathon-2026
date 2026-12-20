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
            "email": "Jamie.Patel@Example.test",
            "notes": "Called and discussed car lessons",
            "follow_up_on": "2027-01-15",
            "status": "contacted",
        },
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Jamie Patel"
    assert response.json()["phone"] == "9876543211"
    assert response.json()["email"] == "jamie.patel@example.test"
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

    learner = make_learner(status="prospect", email="trial-convert@example.test")
    course = factory(Course, code="TRIAL_CONVERT", name="Car", vehicle_type="car",
                     price=7500, lesson_minutes=45, lesson_count=20)
    enquiry.course_id = course.id
    enquiry.email = learner.email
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
    from types import SimpleNamespace
    with pytest.raises(AppError) as error:
        update_enquiry(db, enquiry.id, {"status": "trial_done"}, SimpleNamespace(role="staff"))
    assert error.value.status == 409
    assert error.value.code == "INVALID_TRANSITION"


def test_enquiry_email_is_optional_normalized_and_staff_only(client, auth_headers):
    body = {"full_name": "Optional Email", "phone": "9876543212", "source": "call"}
    staff_headers = auth_headers("staff")
    assert client.get("/v1/auth/me", headers=staff_headers).json()["role"] == "staff"
    created = client.post("/v1/enquiries", headers=staff_headers, json=body)
    assert created.status_code == 201
    assert created.json()["email"] is None

    invalid = client.post("/v1/enquiries", headers=staff_headers,
                          json={**body, "phone": "9876543213", "email": "not-an-email"})
    assert invalid.status_code == 422
    valid = client.post("/v1/enquiries", headers=staff_headers,
                        json={**body, "phone": "9876543214", "email": "  New.Learner@Example.test "})
    assert valid.status_code == 201
    assert valid.json()["email"] == "new.learner@example.test"

    patch = client.patch(f"/v1/enquiries/{valid.json()['id']}", headers=staff_headers,
                         json={"email": "updated@example.test"})
    assert patch.status_code == 200 and patch.json()["email"] == "updated@example.test"


def test_owner_cannot_create_or_update_enquiries(client, auth_headers, enquiry):
    owner_headers = auth_headers("owner")
    assert client.get("/v1/enquiries", headers=owner_headers).status_code == 200
    denied = client.patch(f"/v1/enquiries/{enquiry.id}", headers=owner_headers,
                          json={"email": "owner@example.test"})
    assert denied.status_code == 403


def test_owner_cannot_create_enquiries(client, auth_headers):
    owner_headers = auth_headers("owner")
    assert client.post("/v1/enquiries", headers=owner_headers, json={
        "full_name": "Owner Attempt", "phone": "9876543212", "source": "call",
    }).status_code == 403
