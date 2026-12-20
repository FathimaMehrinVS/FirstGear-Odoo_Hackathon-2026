from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from app.core.errors import AppError
from app.modules.auth.models import User
from app.core.security import create_access_token
from app.modules.billing import service
from app.modules.billing.schemas import PaymentCreate
from app.modules.enrollment.service import get_lesson_balance
from app.modules.learners.models import Learner
from app.modules.scheduling.models import Lesson


def test_learner_invoice_reads_are_self_scoped(client, db, make_user, make_learner, make_enrollment):
    from app.core.security import create_access_token
    from app.modules.billing.service import create_course_invoice
    from app.modules.crm.models import Course

    user = make_user("learner")
    learner = make_learner(user_id=user.id, email=user.email)
    enrollment = make_enrollment(learner)
    course = db.get(Course, enrollment.course_id)
    invoice = create_course_invoice(db, learner, enrollment, course, commit=False)
    other = make_learner(email="private-invoice@example.test")
    other_enrollment = make_enrollment(other)
    other_invoice = create_course_invoice(db, other, other_enrollment,
                                          db.get(Course, other_enrollment.course_id), commit=False)
    db.commit()
    headers = {"Authorization": "Bearer " + create_access_token(user.id, user.password_hash)}

    listed = client.get("/v1/invoices", headers=headers,
                        params={"learner_id": other.id}).json()
    assert [item["id"] for item in listed["items"]] == [invoice.id]
    assert client.get(f"/v1/invoices/{invoice.id}", headers=headers).status_code == 200
    assert client.get(f"/v1/invoices/{other_invoice.id}", headers=headers).status_code == 404


def test_scope_and_credits(client, db, factory, make_instructor, make_enrollment, auth_headers):
    teacher = make_instructor()
    enr = make_enrollment()
    url = f"/v1/enrollments/{enr.id}"
    headers = {"Authorization": "Bearer " + create_access_token(teacher.user_id, db.get(User, teacher.user_id).password_hash)}
    staff = auth_headers("staff")
    db.commit()
    for suffix in ("", "/balance"):
        assert client.get(url + suffix, headers=headers).status_code == 404
        assert client.get(url + suffix, headers=staff).status_code == 200
    for i, kind in enumerate(["course", "extra", "trial", "refresher"]):
        start = datetime.now(timezone.utc) + timedelta(days=i+1)
        factory(Lesson, learner_id=enr.learner_id, enrollment_id=enr.id, instructor_id=teacher.id,
                starts_at=start, ends_at=start+timedelta(minutes=45), lesson_type=kind)
    db.commit()
    assert client.get(url, headers=headers).status_code == 200
    assert client.get(url+"/balance", headers=headers).json()["remaining"] == 19
    assert get_lesson_balance(db, enr.id).booked == 1
    preview = url + "/credit-snapshot"
    assert client.get(preview, headers=staff).json()["kind"] == "course"
    enr.lessons_total = 1
    db.commit()
    quote = client.get(preview, headers=staff).json()
    assert quote["kind"] == "extra" and Decimal(str(quote["price"])) == 531
    assert client.get(preview, headers=headers).status_code == 403


def test_invoice_identity(db, client, auth_headers, make_enrollment, make_learner):
    enrollment = make_enrollment()
    headers = auth_headers("staff")
    body = dict(learner_id=make_learner().id, enrollment_id=enrollment.id,
                items=[dict(item_type="course_fee", description="Car", unit_price=1)])
    db.commit()

    def issue():
        return client.post("/v1/invoices", headers=headers, json=body).status_code
    assert issue() == 404
    body["learner_id"] = enrollment.learner_id
    assert issue() == 422
    body["items"][0]["unit_price"] = 7500
    assert issue() == 201
    assert issue() == 409


def test_refresher_snapshot_and_paid_guard(db, make_enrollment, factory, make_instructor):
    enr = make_enrollment(price_snapshot=700)
    course = db.get(service.Course, enr.course_id)
    course.is_per_lesson = True
    invoice = service.create_course_invoice(db, db.get(Learner, enr.learner_id), enr)
    assert invoice.total_amount == 0
    for i in range(2):
        start = datetime.now(timezone.utc) + timedelta(days=i+1)
        lesson = factory(Lesson, learner_id=enr.learner_id, enrollment_id=enr.id,
                         instructor_id=make_instructor().id, starts_at=start,
                         ends_at=start+timedelta(hours=1), lesson_type="refresher")
        item = service.add_lesson_charge(db, enr, lesson)
        assert service.add_lesson_charge(db, enr, lesson).id == item.id
    assert invoice.total_amount == Decimal("1652")
    service.record_payment(db, invoice.id, PaymentCreate(amount=1652, method="cash"), "invoice-key")
    with pytest.raises(AppError):
        service.void_lesson_charge(db, enr, lesson)


def test_conversion_handoff(db, make_enrollment, make_learner, make_user, make_instructor, factory, monkeypatch):
    from app.modules.crm.models import Enquiry
    from app.modules.enrollment.service import activate_and_enroll
    from app.modules.enrollment.models import ConversionReceipt

    course_id = make_enrollment().course_id
    user = make_user("staff")
    prospect = make_learner(status="prospect", email="convert@example.test")
    enquiry = factory(Enquiry, learner_id=prospect.id, full_name=prospect.full_name, phone=prospect.phone,
                      source="call", course_id=course_id, status="trial_done")
    args = db, user, enquiry.id, prospect.id, course_id, "convert-once"
    with pytest.raises(AppError):
        activate_and_enroll(*args)
    now = datetime.now(timezone.utc)
    factory(Lesson, instructor_id=make_instructor().id, learner_id=prospect.id, starts_at=now-timedelta(hours=1),
            ends_at=now, status="completed", lesson_type="trial", idempotency_key=f"trial-enquiry-{enquiry.id}")
    db.commit()
    verified_email = prospect.email
    prospect.email = None  # New CRM prospects currently have no email capture field.
    db.commit()
    with pytest.raises(AppError) as missing_email:
        activate_and_enroll(*args)
    assert missing_email.value.status == 422
    assert missing_email.value.code == "CONTACT_REQUIRED"
    assert prospect.status == "prospect" and prospect.user_id is None
    prospect.email = verified_email
    db.commit()
    collision = make_learner(email="already-used@example.test")
    identity = {"full_name": prospect.full_name, "phone": prospect.phone,
                "email": prospect.email}
    with pytest.raises(AppError) as duplicate_identity:
        activate_and_enroll(*args, identity={**identity, "email": collision.email})
    assert duplicate_identity.value.status == 409
    assert prospect.status == "prospect" and prospect.user_id is None
    owner = make_user("owner")
    with pytest.raises(AppError) as owner_denied:
        activate_and_enroll(db, owner, enquiry.id, prospect.id, course_id, "owner-convert")
    assert owner_denied.value.status == 403
    assert prospect.user_id is None
    with monkeypatch.context() as patch:
        def fail(*args, **kwargs):
            raise RuntimeError("Invoice failure")
        patch.setattr(service, "create_course_invoice", fail)
        with pytest.raises(RuntimeError):
            activate_and_enroll(*args, identity=identity)
        db.rollback()
        assert prospect.user_id is None and db.get(ConversionReceipt, enquiry.id) is None
    result = activate_and_enroll(*args, identity=identity)
    assert result["activation_state"] == "pending"
    enquiry.status = "converted"
    db.commit()
    make_enrollment(prospect)
    assert activate_and_enroll(*args, identity=identity) == result
