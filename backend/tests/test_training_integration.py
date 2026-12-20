"""Run real CRM, scheduling and billing services on disposable test records."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from itertools import count

import pytest
from sqlalchemy import Column, DateTime, Integer, String, Table, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import Base
from app.core.errors import AppError
from app.modules.auth.models import AccessGrant, User
from app.modules.billing.models import Invoice, InvoiceItem
from app.modules.crm import service as crm
from app.modules.crm.models import Course, Enquiry
from app.modules.crm.schemas import ConvertRequest, TrialRequest, EnquiryCreate
from app.modules.instructors.models import Instructor
from app.modules.instructors.service import LOCAL
from app.modules.scheduling import service as training
from app.modules.scheduling.models import Lesson, Skill
from app.modules.scheduling.router import Booking, Completion


@pytest.fixture
def integrated():
    from app.modules.licensing.models import LicenceApplication  # register the receipt's optional FK target
    from app.modules.notifications.models import Notification  # register payment event storage

    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    # Keep the lightweight fallback when the fleet model isn't loaded.
    vehicle = Table("vehicles", Base.metadata, Column("id", Integer, primary_key=True),
                    Column("vehicle_type", String), Column("status", String),
                    Column("deleted_at", DateTime)) if "vehicles" not in Base.metadata.tables else None
    try:
        with engine.connect() as connection:
            numbers = count(1)
            connection.connection.driver_connection.create_function("nextval", 1, lambda _: next(numbers))
            tables = ("users", "access_grants", "learners", "courses", "enquiries", "enrollments", "conversion_receipts",
                      "licence_applications", "instructors",
                      "instructor_absences", "vehicles", "lessons", "skills", "lesson_skill_ratings",
                      "invoices", "invoice_items", "payments", "notifications")
            Base.metadata.create_all(connection, tables=[Base.metadata.tables[name] for name in tables])
            connection.commit()
        with Session(engine, expire_on_commit=False) as db:
            details = {"registration_no": "MH12AB1234", "display_name": "Car 1"} if vehicle is None else {}
            db.execute(Base.metadata.tables["vehicles"].insert().values(
                id=1, vehicle_type="car", status="active", **details))
            for uid, role in [(1, "staff"), (2, "instructor"), (3, "instructor")]:
                db.add(User(id=uid, full_name="Test", email=f"{uid}@example.org", role=role, password_hash="-"))
            db.add(Instructor(id=1, user_id=2, shift="both", gender="female", hourly_rate=250))
            db.add(Skill(id=1, code="park", name="Parking", vehicle_type="car"))
            db.add(Course(id=1, code="CAR_LEARNER", name="Car", vehicle_type="car", price=1000,
                          lesson_minutes=45, lesson_count=1, extra_lesson_price=450, gst_rate=18))
            db.add(Enquiry(id=1, full_name="Prospect", phone="9000000000", course_id=1, source="call"))
            db.commit()
            yield db
    finally:
        if vehicle is not None:
            Base.metadata.remove(vehicle)
        engine.dispose()


def test_trial_to_invoice(integrated, monkeypatch):
    db = integrated
    start = datetime.now(LOCAL).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=2)
    staff = db.get(User, 1)
    enquiry = crm.create_enquiry(db, EnquiryCreate(full_name="Test prospect", phone="9000000012",
                                 course_id=1, source="call", wants_trial=True, pickup_address="Gate 2"), staff)
    trial = crm.book_trial(db, enquiry.id, TrialRequest(starts_at=start,
                           prefers_female_instructor=True, date_of_birth=date(1999, 1, 1)), staff)
    lesson = db.get(Lesson, trial["lesson_id"])
    assert lesson.enrollment_id is None
    assert lesson.is_pickup and lesson.pickup_address == "Gate 2"
    assert lesson.instructor_id == 1 and lesson.vehicle_id == 1
    outcome = Completion(ratings={1: 4}, remarks="Good control")
    with pytest.raises(AppError) as denied:
        training.finish(db, db.get(User, 3), lesson.id, outcome, start)
    assert denied.value.status == 403
    assert db.get(Enquiry, enquiry.id).status == "trial_scheduled"
    training.finish(db, db.get(User, 2), lesson.id, outcome, start)
    db.commit()
    assert db.get(Enquiry, enquiry.id).status == "trial_done"
    from app.modules.learners.models import Learner
    db.get(Learner, trial["learner_id"]).email = "prospect@example.org"
    db.commit()
    from app.modules.enrollment.models import ConversionReceipt, Enrollment
    from app.modules.billing import service as billing
    def fail_invoice(*args, **kwargs):
        raise RuntimeError("invoice unavailable")
    with monkeypatch.context() as patch:
        patch.setattr(billing, "create_course_invoice", fail_invoice)
        with pytest.raises(RuntimeError):
            crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    db.refresh(enquiry)
    assert enquiry.status == "trial_done"
    assert db.get(ConversionReceipt, enquiry.id) is None
    assert db.scalar(select(Enrollment.id).where(
        Enrollment.learner_id == trial["learner_id"], Enrollment.course_id == 1)) is None
    result = crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    assert result["learner_id"] == trial["learner_id"]
    assert result["activation_state"] == "pending"
    assert result["balance"]["remaining"] == 1
    replay = crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    assert {key: replay[key] for key in ("learner_id", "enrollment_id", "invoice_id", "licence_application_id", "activation_state")} == {
        key: result[key] for key in ("learner_id", "enrollment_id", "invoice_id", "licence_application_id", "activation_state")
    }
    from fastapi.testclient import TestClient
    from app.core.db import get_db
    from app.core.security import create_access_token
    from app.main import create_app
    learner = db.get(Learner, trial["learner_id"])
    learner_account = db.get(User, learner.user_id)
    assert learner_account and not learner_account.is_active and learner_account.password_hash == "!"
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    http = TestClient(app)
    staff_headers = {"Authorization": "Bearer " + create_access_token(staff.id, staff.password_hash),
                     "Idempotency-Key": "activate-converted-prospect"}
    invite_response = http.post("/v1/admin/invitations", headers=staff_headers,
        json={"role": "learner", "learner_id": learner.id, "email": learner.email})
    assert invite_response.status_code == 200
    activation = {"email": learner.email, "token": invite_response.json()["token"],
                  "password": "Learner-Activation-Integration-Test!"}
    assert http.post("/v1/auth/activate", json=activation).status_code == 200
    assert http.post("/v1/auth/activate", json=activation).status_code == 404
    learner_login = http.post("/v1/auth/login", json={"email": learner.email, "password": activation["password"]})
    assert learner_login.status_code == 200
    learner_bearer = {"Authorization": "Bearer " + learner_login.json()["access_token"]}
    assert http.get("/v1/auth/me", headers=learner_bearer).json()["learner_id"] == learner.id
    replay_after_activation = crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    assert replay_after_activation["activation_state"] == "active"
    from app.modules.enrollment.service import enroll
    scooter_course = Course(id=2, code="SCOOTER_BASIC", name="Scooter", vehicle_type="scooter",
                            price=Decimal("800"), lesson_minutes=30, lesson_count=1,
                            extra_lesson_price=Decimal("300"), gst_rate=Decimal("18"), min_age=16)
    db.add(scooter_course)
    db.flush()
    enroll(db, trial["learner_id"], scooter_course.id, commit=False)
    db.commit()
    replay_with_other_enrollment = crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    assert {key: replay_with_other_enrollment[key] for key in ("learner_id", "enrollment_id", "invoice_id", "licence_application_id", "activation_state")} == {
        **{key: result[key] for key in ("learner_id", "enrollment_id", "invoice_id", "licence_application_id")},
        "activation_state": "active",
    }
    invoice = db.get(Invoice, result["invoice_id"])
    original = invoice.total_amount
    assert original == Decimal("1180.00")
    from app.modules.billing.service import record_payment, get_revenue_summary
    from app.modules.billing.schemas import PaymentCreate
    payment = PaymentCreate(amount="250.25", method="upi")
    receipt = record_payment(db, invoice.id, payment, "test-payment", staff)
    assert receipt["balance_due"] == Decimal("929.75")
    assert record_payment(db, invoice.id, payment, "test-payment", staff) == receipt
    assert get_revenue_summary(db)["total"] == Decimal("250.25")
    with pytest.raises(AppError) as excess:
        record_payment(db, invoice.id, PaymentCreate(amount="930", method="cash"), "overpayment", staff)
    assert excess.value.code == "OVERPAYMENT"
    def reserve(day):
        req = Booking(enrollment_id=result["enrollment_id"], instructor_id=1,
                      vehicle_id=1, starts_at=start + timedelta(days=day))
        return training.book_lesson(db, staff, req, f"reserve-{day}")
    assert reserve(1).lesson_type == "course"
    extra = reserve(2)
    assert extra.lesson_type == "extra"
    assert reserve(2).id == extra.id
    assert invoice.total_amount == original + Decimal("531.00")
    training.cancel_lesson(db, staff, extra.id, "Change of plans", now=start)
    db.commit()
    db.refresh(invoice)
    assert invoice.total_amount == original
    assert not db.scalar(select(InvoiceItem).where(InvoiceItem.lesson_id == extra.id))


def test_trial_cancel_no_show_and_retry_are_unbilled(integrated):
    db = integrated
    staff = db.get(User, 1)
    enquiry = crm.create_enquiry(db, EnquiryCreate(
        full_name="Retry prospect", phone="9000000022", course_id=1, source="whatsapp"), staff)
    first_start = datetime.now(LOCAL).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=3)
    first_body = TrialRequest(starts_at=first_start, date_of_birth=date(1998, 1, 1))

    first = crm.book_trial(db, enquiry.id, first_body, staff, "trial-attempt-one")
    duplicate_first = crm.book_trial(db, enquiry.id, first_body, staff, "trial-attempt-one")
    assert duplicate_first["lesson_id"] == first["lesson_id"]
    first_lesson = db.get(Lesson, first["lesson_id"])
    training.cancel_lesson(db, staff, first_lesson.id, "Learner unavailable", first_start - timedelta(hours=4))
    db.commit()
    assert first_lesson.status == "cancelled"
    assert db.get(Enquiry, enquiry.id).status == "contacted"
    with pytest.raises(AppError) as repeated_cancel:
        training.cancel_lesson(db, staff, first_lesson.id, "Repeat", first_start - timedelta(hours=4))
    assert repeated_cancel.value.status == 409

    second_start = first_start + timedelta(days=1)
    second = crm.book_trial(db, enquiry.id, TrialRequest(
        starts_at=second_start, date_of_birth=date(1998, 1, 1)), staff, "trial-attempt-two")
    assert second["lesson_id"] != first["lesson_id"]
    second_lesson = db.get(Lesson, second["lesson_id"])
    assigned_instructor = db.get(Instructor, second_lesson.instructor_id)
    training.finish(db, db.get(User, assigned_instructor.user_id), second_lesson.id,
                    now=second_start)
    db.commit()
    assert second_lesson.status == "no_show"
    assert db.get(Enquiry, enquiry.id).status == "contacted"

    third_start = second_start + timedelta(days=1)
    third = crm.book_trial(db, enquiry.id, TrialRequest(
        starts_at=third_start, date_of_birth=date(1998, 1, 1)), staff, "trial-attempt-three")
    assert len({first["lesson_id"], second["lesson_id"], third["lesson_id"]}) == 3
    assert db.get(Lesson, first["lesson_id"]).status == "cancelled"
    assert db.get(Lesson, second["lesson_id"]).status == "no_show"
    assert db.scalar(select(Invoice.id).where(Invoice.learner_id == first["learner_id"])) is None
    from app.modules.enrollment.models import Enrollment
    assert db.scalar(select(Enrollment.id).where(Enrollment.learner_id == first["learner_id"])) is None


def test_staff_to_learner_workflow_uses_real_api_routes(integrated):
    from fastapi.testclient import TestClient
    from app.core.db import get_db
    from app.core.security import create_access_token
    from app.main import create_app
    from app.modules.enrollment.models import Enrollment
    from app.modules.learners.models import Learner

    db = integrated
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)

    def role_headers(role, **extra):
        ids = {"staff": 1, "instructor": 2, "owner": 4}
        user = db.get(User, ids[role])
        return {"Authorization": "Bearer " + create_access_token(user.id, user.password_hash), **extra}

    payload = {"full_name": "Fresh API Prospect", "phone": "9876500012",
               "source": "call", "course_id": 1}
    created = client.post("/v1/enquiries", headers=role_headers("staff"), json=payload)
    assert created.status_code == 201 and created.json()["email"] is None
    enquiry_id = created.json()["id"]

    owner = User(id=4, full_name="Owner", email="owner@example.org", role="owner", password_hash="-")
    db.add(owner)
    db.commit()
    assert client.get("/v1/enquiries", headers=role_headers("owner")).status_code == 200
    assert client.post("/v1/enquiries", headers=role_headers("owner"),
                       json={**payload, "phone": "9876500013"}).status_code == 403
    assert client.patch(f"/v1/enquiries/{enquiry_id}", headers=role_headers("owner"),
                        json={"email": "x@example.test"}).status_code == 403
    assert client.post(f"/v1/enquiries/{enquiry_id}/trial",
        headers=role_headers("owner", **{"Idempotency-Key": "owner-trial-key"}),
        json={"starts_at": (datetime.now(LOCAL)+timedelta(days=1)).isoformat(),
              "date_of_birth": "1999-01-01"}).status_code == 403
    assert client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("owner"),
                       json={"email": "x@example.test"}).status_code == 403
    assert client.get("/v1/lessons", headers=role_headers("owner")).status_code == 200
    assert client.post("/v1/lessons", headers=role_headers("owner", **{"Idempotency-Key": "owner-booking"}),
                       json={"enrollment_id": 1, "starts_at": "2035-01-02T08:00:00+05:30"}).status_code == 403

    starts_at = datetime.now(LOCAL).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=3)
    trial_response = client.post(f"/v1/enquiries/{enquiry_id}/trial",
        headers=role_headers("staff", **{"Idempotency-Key": "staff-trial-api-1"}),
        json={"starts_at": starts_at.isoformat(), "date_of_birth": "1999-01-01"})
    assert trial_response.status_code == 201
    trial = trial_response.json()
    prospect = db.get(Learner, trial["learner_id"])
    missing_email = client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("staff"), json={})
    assert missing_email.status_code == 422 and missing_email.json()["code"] == "CONTACT_REQUIRED"
    invalid = client.patch(f"/v1/enquiries/{enquiry_id}", headers=role_headers("staff"),
                           json={"email": "not-email"})
    assert invalid.status_code == 422
    updated = client.patch(f"/v1/enquiries/{enquiry_id}", headers=role_headers("staff"),
                           json={"email": "Fresh.Learner@Example.test"})
    assert updated.status_code == 200 and updated.json()["email"] == "fresh.learner@example.test"
    assert prospect.email == "fresh.learner@example.test"
    assert client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("staff"),
                       json={"email": prospect.email}).status_code == 409

    lesson = db.get(Lesson, trial["lesson_id"])
    lesson.starts_at = datetime.now(timezone.utc) - timedelta(minutes=45)
    lesson.ends_at = datetime.now(timezone.utc) - timedelta(minutes=15)
    db.commit()
    completed = client.post(f"/v1/lessons/{lesson.id}/complete", headers=role_headers("instructor"),
                            json={"ratings": {"1": 4}})
    assert completed.status_code == 200 and completed.json()["status"] == "completed"
    assert db.get(Enquiry, enquiry_id).status == "trial_done"

    identity = {"full_name": "Fresh API Prospect", "phone": "9876500012",
                "email": "fresh.learner@example.test", "course_id": 1}
    malformed = client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("staff"),
                            json={**identity, "email": "bad-email"})
    assert malformed.status_code == 422
    converted = client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("staff"), json=identity)
    assert converted.status_code == 201
    result = converted.json()
    assert result["activation_state"] == "pending"
    assert result["balance"]["remaining"] == 1
    replay = client.post(f"/v1/enquiries/{enquiry_id}/convert", headers=role_headers("staff"), json=identity)
    assert replay.status_code == 201
    assert replay.json()["enrollment_id"] == result["enrollment_id"]
    assert replay.json()["invoice_id"] == result["invoice_id"]
    assert db.get(Enquiry, enquiry_id).status == "converted"
    assert db.get(Enrollment, result["enrollment_id"]).learner_id == prospect.id

    forbidden_invite = client.post("/v1/admin/invitations",
        headers=role_headers("owner", **{"Idempotency-Key": "owner-learner-inv"}),
        json={"role": "learner", "learner_id": prospect.id, "email": prospect.email})
    assert forbidden_invite.status_code == 403
    invite_headers = role_headers("staff", **{"Idempotency-Key": "staff-learner-inv-1"})
    invite = client.post("/v1/admin/invitations", headers=invite_headers,
        json={"role": "learner", "learner_id": prospect.id, "email": prospect.email})
    assert invite.status_code == 200
    first_token = invite.json()["token"]
    grant = db.scalar(select(AccessGrant).where(AccessGrant.subject == f"activate:{prospect.user_id}"))
    grant.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    password = "Fresh-Learner-Password-123!"
    assert client.post("/v1/auth/activate", json={"email": prospect.email, "token": first_token, "password": password}).status_code == 404

    reissued = client.post("/v1/admin/invitations", headers=role_headers("staff", **{"Idempotency-Key": "staff-learner-inv-2"}),
        json={"role": "learner", "learner_id": prospect.id, "email": prospect.email})
    assert reissued.status_code == 200
    token = reissued.json()["token"]
    assert token != first_token
    assert client.post("/v1/auth/activate", json={"email": prospect.email, "token": first_token, "password": password}).status_code == 404
    assert client.post("/v1/auth/activate", json={"email": prospect.email, "token": token, "password": password}).status_code == 200
    assert client.post("/v1/auth/activate", json={"email": prospect.email, "token": token, "password": password}).status_code == 404

    login = client.post("/v1/auth/login", json={"email": prospect.email, "password": password})
    assert login.status_code == 200
    learner_headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    me = client.get("/v1/auth/me", headers=learner_headers).json()
    assert me["role"] == "learner" and me["learner_id"] == prospect.id
    assert client.get(f"/v1/enrollments/{result['enrollment_id']}", headers=learner_headers).status_code == 200
    assert client.get(f"/v1/enrollments/{result['enrollment_id']}/balance", headers=learner_headers).status_code == 200
    invoices = client.get("/v1/invoices", headers=learner_headers,
                          params={"learner_id": 999999}).json()
    assert [row["id"] for row in invoices["items"]] == [result["invoice_id"]]
    assert client.get(f"/v1/invoices/{result['invoice_id']}", headers=learner_headers).status_code == 200

    lesson_day = (datetime.now(LOCAL).date() + timedelta(days=5)).isoformat()
    options = client.get("/v1/scheduling/enrollments", headers=learner_headers).json()
    assert [row["id"] for row in options] == [result["enrollment_id"]]
    choices = client.get("/v1/availability", headers=learner_headers,
                         params={"enrollment_id": result["enrollment_id"], "date": lesson_day}).json()
    assert choices
    booked = client.post("/v1/lessons", headers={**learner_headers, "Idempotency-Key": "learner-booking-api"},
                         json={"enrollment_id": result["enrollment_id"], "starts_at": choices[0]["starts_at"]})
    assert booked.status_code == 200
    assert booked.json()["instructor_id"] == 1
    instructor = db.get(User, 2)
    instructor_headers = {"Authorization": "Bearer " + create_access_token(instructor.id, instructor.password_hash)}
    lessons = client.get("/v1/lessons", headers=instructor_headers, params={"date": lesson_day}).json()
    assert any(row["id"] == booked.json()["id"] for row in lessons)
def test_picker_filters_active_enrollments_and_scopes_accounts(integrated):
    from app.modules.enrollment.models import Enrollment
    from app.modules.learners.models import Learner

    db = integrated
    for uid in (4, 5, 6):
        db.add(User(id=uid, full_name="Learner", email=f"{uid}@example.org",
                    role="learner", password_hash="-"))
        db.add(Learner(id=uid, user_id=uid, full_name=f"Student {uid}",
                       phone=f"900000000{uid}", status="active"))
        db.add(Enrollment(id=uid, learner_id=uid, course_id=1, lessons_total=10,
                          price_snapshot=1000, status="completed" if uid == 6 else "active"))
    db.commit()
    assert [o["id"] for o in training.booking_options(db, db.get(User, 1))] == [4, 5]
    assert training.booking_options(db, db.get(User, 4)) == [
        {"id": 4, "learner": "Student 4", "course": "Car"}
    ]
    assert not training.booking_options(db, db.get(User, 6))
def test_refresher_per_lesson(integrated):
    from app.modules.enrollment.models import Enrollment
    from app.modules.learners.models import Learner

    db = integrated
    course = db.get(Course, 1)
    course.is_per_lesson, course.lesson_minutes, course.price = True, 60, Decimal("700")
    db.add(Learner(id=8, full_name="Test", phone="9100000000", status="active"))
    db.add(Enrollment(id=8, course_id=1, learner_id=8, price_snapshot=700))
    db.commit()
    start = datetime.now(LOCAL).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=4)
    req = Booking(enrollment_id=8, instructor_id=1, vehicle_id=1, starts_at=start)
    row = training.book_lesson(db, db.get(User, 1), req, "refresher")
    assert row.lesson_type == "refresher"
    assert row.ends_at - row.starts_at == timedelta(hours=1)
    assert db.scalar(select(InvoiceItem.line_total)) == Decimal("826.00")
    training.cancel_lesson(db, db.get(User, 1), row.id, None)
    db.flush()
    assert db.scalar(select(Invoice.total_amount)) == 0


def test_other_learner_and_financial_routes(integrated):
    from fastapi.testclient import TestClient
    from sqlalchemy.pool import StaticPool
    from app.main import create_app
    from app.core.db import get_db
    from app.core.deps import get_current_user
    from app.modules.enrollment.models import Enrollment
    from app.modules.learners.models import Learner

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.connect() as conn:
        integrated.connection().connection.driver_connection.backup(conn.connection.driver_connection)
    with Session(engine, expire_on_commit=False) as db:
        db.add(Learner(id=8, user_id=8, full_name="Other", phone="9100000001", status="active"))
        db.add(Enrollment(id=8, course_id=1, learner_id=8, price_snapshot=700))
        db.commit()
        actor = User(id=9, role="learner")
        actor.learner_id = 9
        app = create_app()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user] = lambda: actor
        client = TestClient(app)
        for path in ("learners/8", "learners/8/progress", "enrollments/8",
                     "enrollments/8/balance", "enrollments/8/lesson-balance", "parent/invalid"):
            assert client.get("/v1/" + path).status_code == 404
        for path in ("dues", "vehicles", "instructors"):
            assert client.get("/v1/" + path).status_code == 403
        assert client.get("/v1/invoices").status_code == 200
        assert client.get("/v1/invoices/8").status_code == 404
        assert client.post("/v1/invoices/8/payments", headers={"Idempotency-Key":"test-only"},
                           json={"method":"cash","amount":100}).status_code == 403
        assert client.post("/v1/lessons", headers={"Idempotency-Key":"test-only"},
                           json={"enrollment_id":8,"instructor_id":1,"vehicle_id":1,
                                 "starts_at":"2035-01-02T08:00:00+05:30"}).status_code == 404
        actor.role = "staff"
        assert client.delete("/v1/vehicles/1").status_code == 403
