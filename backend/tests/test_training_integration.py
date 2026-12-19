"""Run real CRM, scheduling and billing services on disposable test records."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import count

import pytest
from sqlalchemy import Column, DateTime, Integer, String, Table, create_engine, select
from sqlalchemy.orm import Session

from app.core.db import Base
from app.core.errors import AppError
from app.modules.auth.models import User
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
    engine = create_engine("sqlite://")
    # Keep the lightweight fallback when the fleet model isn't loaded.
    vehicle = Table("vehicles", Base.metadata, Column("id", Integer, primary_key=True),
                    Column("vehicle_type", String), Column("status", String),
                    Column("deleted_at", DateTime)) if "vehicles" not in Base.metadata.tables else None
    try:
        with engine.connect() as connection:
            numbers = count(1)
            connection.connection.driver_connection.create_function("nextval", 1, lambda _: next(numbers))
            tables = ("users", "learners", "courses", "enquiries", "enrollments", "instructors",
                      "instructor_absences", "vehicles", "lessons", "skills", "lesson_skill_ratings",
                      "invoices", "invoice_items", "payments")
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


def test_trial_to_invoice(integrated):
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
    result = crm.convert_enquiry(db, enquiry.id, ConvertRequest(), staff)
    assert result["learner_id"] == trial["learner_id"]
    assert result["balance"]["remaining"] == 1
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
        for path in ("invoices/8", "invoices", "dues", "vehicles", "instructors"):
            assert client.get("/v1/" + path).status_code == 403
        assert client.post("/v1/invoices/8/payments", headers={"Idempotency-Key":"test-only"},
                           json={"method":"cash","amount":100}).status_code == 403
        assert client.post("/v1/lessons", headers={"Idempotency-Key":"test-only"},
                           json={"enrollment_id":8,"instructor_id":1,"vehicle_id":1,
                                 "starts_at":"2035-01-02T08:00:00+05:30"}).status_code == 404
        actor.role = "staff"
        assert client.delete("/v1/vehicles/1").status_code == 403
