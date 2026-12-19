import pytest

from app.core.errors import AppError
from app.modules.crm.models import Enquiry
from app.modules.crm.service import update_enquiry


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


def test_service_rejects_forged_trial_completion(db, enquiry):
    with pytest.raises(AppError) as error:
        update_enquiry(db, enquiry.id, {"status": "trial_done"})
    assert error.value.status == 409
    assert error.value.code == "INVALID_TRANSITION"
