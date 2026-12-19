from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from app.core.errors import AppError
from app.core.security import create_access_token
from app.modules.billing import service
from app.modules.billing.schemas import PaymentCreate
from app.modules.enrollment.service import get_lesson_balance
from app.modules.learners.models import Learner
from app.modules.scheduling.models import Lesson


def test_scope_and_credits(client, db, factory, make_instructor, make_enrollment, auth_headers):
    teacher = make_instructor()
    enr = make_enrollment()
    url = f"/v1/enrollments/{enr.id}"
    headers = {"Authorization": "Bearer " + create_access_token(teacher.user_id)}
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
