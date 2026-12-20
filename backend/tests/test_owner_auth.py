from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from sqlalchemy import select
from app.modules.auth.models import AccessGrant, User


def test_learner_activation(client, db, factory, make_enrollment, make_learner, auth_headers):
    from app.modules.billing.service import create_course_invoice
    from app.modules.crm.models import Course, Enquiry
    from app.modules.enrollment.models import ConversionReceipt
    learner = make_learner(email="student@example.test")
    enrollment = make_enrollment(learner)
    invoice = create_course_invoice(db, learner, enrollment, db.get(Course, enrollment.course_id), commit=False)
    enquiry = factory(Enquiry, full_name=learner.full_name, phone=learner.phone, source="call",
                      course_id=enrollment.course_id, learner_id=learner.id, status="converted")
    receipt = factory(ConversionReceipt, enquiry_id=enquiry.id, enrollment_id=enrollment.id,
                      invoice_id=invoice.id, activation_state="pending", request_key="activation-receipt")
    headers = dict(auth_headers("staff"), **{"Idempotency-Key": "learner-invite"})
    owner = auth_headers("owner")
    db.commit()
    body = dict(role="learner", learner_id=learner.id, email=learner.email)
    url = "/v1/admin/invitations"
    assert client.post(url, json=body, headers=dict(owner, **{"Idempotency-Key": "owner-learner-invite"})).status_code == 403
    invite = client.post(url, json=body, headers=headers).json()
    assert "token" not in client.post(url, json=body, headers=headers).json()
    assert not db.get(User, invite["user_id"]).is_active
    assert client.post(url, json={**body, "role":"staff"}, headers=headers).status_code == 403
    credentials = dict(email=learner.email, password=token_urlsafe(20), token=invite["token"])
    assert client.post("/v1/auth/activate", json=credentials).status_code == 200
    db.refresh(receipt)
    assert receipt.activation_state == "active"
    assert client.post("/v1/auth/activate", json=credentials).status_code == 404
    login = client.post("/v1/auth/login", json=dict(email=learner.email, password=credentials["password"]))
    bearer = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert client.get("/v1/auth/me", headers=bearer).json()["learner_id"] == learner.id
    assert client.patch(f"/v1/admin/users/{learner.user_id}", headers=owner,
                        json={"is_active":False}).status_code == 200
    assert client.get("/v1/auth/me", headers=bearer).status_code == 401


def test_owner_staff_invitation_activates_as_staff(client, db, auth_headers):
    headers = dict(auth_headers("owner"), **{"Idempotency-Key": "owner-staff-invite-role"})
    invited = client.post("/v1/admin/invitations", headers=headers,
                          json={"role": "staff", "email": "new.staff@example.test",
                                "full_name": "New Staff"})
    assert invited.status_code == 200
    payload = invited.json()
    user = db.get(User, payload["user_id"])
    assert user.role == "staff"
    password = token_urlsafe(20)
    activated = client.post("/v1/auth/activate",
                            json={"email": "new.staff@example.test", "token": payload["token"], "password": password})
    assert activated.status_code == 200
    login = client.post("/v1/auth/login",
                        json={"email": "new.staff@example.test", "password": password})
    assert login.status_code == 200
    profile = client.get("/v1/auth/me", headers={
        "Authorization": "Bearer " + login.json()["access_token"]}).json()
    assert profile["role"] == "staff"
    assert profile["learner_id"] is None
    assert profile["instructor_id"] is None


def test_owner_instructor_invitation_registers_profile_and_login(client, db, auth_headers):
    from app.modules.instructors.models import Instructor
    email = "new.instructor@example.test"
    invited = client.post("/v1/admin/invitations",
        headers=dict(auth_headers("owner"), **{"Idempotency-Key": "owner-instructor-invite-profile"}),
        json={"role": "instructor", "email": email, "full_name": "New Instructor",
              "instructor_profile": {"gender": "female", "shift": "morning",
                                     "hourly_rate": "850.00", "can_teach_car": True,
                                     "can_teach_scooter": False}})
    assert invited.status_code == 200
    payload = invited.json()
    user = db.get(User, payload["user_id"])
    profile = db.scalar(select(Instructor).where(Instructor.user_id == user.id))
    assert user.role == "instructor" and not user.is_active
    assert profile and profile.shift == "morning" and profile.can_teach_car
    password = token_urlsafe(20)
    assert client.post("/v1/auth/activate", json={"email": email, "token": payload["token"],
                                                    "password": password}).status_code == 200
    login = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    current = client.get("/v1/auth/me", headers={
        "Authorization": "Bearer " + login.json()["access_token"]}).json()
    assert current["role"] == "instructor" and current["instructor_id"] == profile.id
    assert current["learner_id"] is None


def test_activation_email_must_match_invitation_without_consuming_token(client, auth_headers):
    invite = client.post("/v1/admin/invitations",
        headers=dict(auth_headers("owner"), **{"Idempotency-Key": "owner-email-check-invite"}),
        json={"role": "staff", "email": "correct.staff@example.test", "full_name": "Staff"}).json()
    bad = client.post("/v1/auth/activate", json={"email": "wrong.staff@example.test",
        "token": invite["token"], "password": token_urlsafe(20)})
    assert bad.status_code == 409
    good = client.post("/v1/auth/activate", json={"email": "correct.staff@example.test",
        "token": invite["token"], "password": token_urlsafe(20)})
    assert good.status_code == 200


def test_owner_and_staff_operational_boundaries(client, db, factory, make_learner,
                                                 make_enrollment, make_vehicle, auth_headers):
    from app.modules.crm.models import Course
    learner = make_learner(email="operations@example.test")
    enrollment = make_enrollment(learner)
    vehicle = make_vehicle()
    course = db.get(Course, enrollment.course_id)
    db.commit()
    owner, staff = auth_headers("owner"), auth_headers("staff")
    payment_headers = {"Idempotency-Key": "role-matrix-pay"}
    db.commit()
    assert client.get("/v1/auth/me", headers=owner).status_code == 200

    assert client.post("/v1/enrollments", headers=owner,
                       json={"learner_id": learner.id, "course_id": enrollment.course_id}).status_code == 403
    assert client.get("/v1/auth/me", headers=owner).status_code == 200
    invoice_body = {"learner_id": learner.id, "enrollment_id": enrollment.id,
                    "items": [{"item_type": "course_fee", "description": course.name,
                               "unit_price": str(enrollment.price_snapshot), "gst_rate": str(course.gst_rate)}]}
    assert client.post("/v1/invoices", headers=owner, json=invoice_body).status_code == 403
    assert client.post("/v1/invoices/999/payments", headers={**owner, **payment_headers},
                       json={"amount": "1.00", "method": "cash"}).status_code == 403
    assert client.patch(f"/v1/learners/{learner.id}", headers=owner,
                        json={"address": "Updated"}).status_code == 403
    assert client.post(f"/v1/licences/enrollments/{enrollment.id}", headers=owner).status_code == 403

    assert client.patch(f"/v1/vehicles/{vehicle.id}/status", headers=staff,
                        json={"status": "breakdown"}).status_code == 403
    assert client.post("/v1/vehicles", headers=staff,
                       json={"registration_no": "MH12AA9901", "display_name": "Staff Car",
                             "vehicle_type": "car"}).status_code == 403
    assert client.patch(f"/v1/vehicles/{vehicle.id}", headers=staff,
                        json={"display_name": "Staff Edit"}).status_code == 403
    assert client.get(f"/v1/vehicles/{vehicle.id}", headers=staff).status_code == 200
    assert client.patch(f"/v1/vehicles/{vehicle.id}/status", headers=owner,
                        json={"status": "breakdown"}).status_code == 200
    assert client.get("/v1/dues", headers=owner).status_code == 200


def test_expiry_and_price(client, db, make_enrollment, auth_headers):
    enr = make_enrollment()
    h = dict(auth_headers("owner"), **{"Idempotency-Key":"invite-key"})
    body = dict(role="staff", email="office@example.test", full_name="Staff")
    invite = client.post("/v1/admin/invitations", json=body, headers=h).json()
    db.scalar(select(AccessGrant)).expires_at = datetime.now(timezone.utc)-timedelta(hours=1)
    db.commit()
    result = client.post("/v1/auth/activate", json=dict(email="office@example.test",token=invite["token"],password=token_urlsafe(20)))
    assert result.status_code == 404
    pricing = dict(price=8000, lesson_count=22, lesson_minutes=45)
    url = f"/v1/admin/courses/{enr.course_id}"
    assert client.patch(url, headers=h, json=pricing).status_code == 200
    assert enr.price_snapshot == 7500 and enr.lessons_total == 20
    assert client.patch(url, headers=h, json={**pricing,"price":-1}).status_code == 422


def test_parent_links(client, db, make_learner, auth_headers, monkeypatch):
    from app.core.config import settings
    learner = make_learner()
    h = auth_headers("staff")
    db.commit()
    url = f"/v1/learners/{learner.id}/parent-link"
    monkeypatch.setattr(settings, "parent_links_enabled", False)
    assert client.get("/v1/parent-sharing", headers=h).json() == {"enabled": False}
    assert client.post(url, headers=h).status_code == 404
    monkeypatch.setattr(settings, "parent_links_enabled", True)
    assert client.get("/v1/parent-sharing", headers=h).json() == {"enabled": True}
    first = client.post(url, headers=h).json()
    assert datetime.fromisoformat(first["expires_at"].replace("Z", "+00:00")).tzinfo is not None
    token = client.post(url, headers=h).json()["token"]
    assert client.get("/v1/parent/" + first["token"]).status_code == 404
    path = "/v1/parent/"+token
    assert client.get(path).status_code == 200
    assert {"due", "invoices"}.isdisjoint(client.get(path).json())
    grant = db.scalar(select(AccessGrant))
    assert token != grant.digest
    grant.expires_at = datetime.now(timezone.utc)-timedelta(hours=1)
    db.commit()
    assert client.get(path).status_code == 404
    path = "/v1/parent/" + client.post(url, headers=h).json()["token"]
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(path).status_code == 404


def test_limits(client, monkeypatch):
    from app.core import login_limits
    monkeypatch.setattr(login_limits, "monotonic", lambda: 1)
    path = "/v1/auth/login"
    assert client.post(path, content=b"a"*8193).status_code == 413
    for _ in range(19):
        assert client.post(path, json={}).status_code == 422
    assert client.post(path, json={}).status_code == 429
    monkeypatch.setattr(login_limits, "monotonic", lambda: 62)
    assert client.post(path, json={}).status_code == 422


def test_provision_on_enrollment(db, make_enrollment, make_learner):
    from app.modules.enrollment.service import enroll
    from app.core.errors import AppError
    import pytest

    course_id = make_enrollment().course_id
    learner = make_learner(email="student@example.test")
    enroll(db, learner.id, course_id, commit=False)
    assert not db.get(User, learner.user_id).is_active
    other = make_learner(email=learner.email)
    with pytest.raises(AppError) as error:
        enroll(db, other.id, course_id, commit=False)
    assert error.value.status == 409
    assert other.user_id is None
