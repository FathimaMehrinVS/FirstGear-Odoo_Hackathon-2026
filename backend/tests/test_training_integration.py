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
from app.modules.crm.schemas import ConvertRequest, TrialRequest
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
    trial = crm.book_trial(db, 1, TrialRequest(starts_at=start, date_of_birth=date(1999, 1, 1)), staff)
    lesson = db.get(Lesson, trial["lesson_id"])
    assert lesson.enrollment_id is None
    outcome = Completion(ratings={1: 4}, remarks="Good control")
    with pytest.raises(AppError) as denied:
        training.finish(db, db.get(User, 3), lesson.id, outcome, start)
    assert denied.value.status == 403
    assert db.get(Enquiry, 1).status == "trial_scheduled"
    training.finish(db, db.get(User, 2), lesson.id, outcome, start)
    db.commit()
    assert db.get(Enquiry, 1).status == "trial_done"
    result = crm.convert_enquiry(db, 1, ConvertRequest(), staff)
    assert result["learner_id"] == trial["learner_id"]
    assert result["balance"]["remaining"] == 1
    invoice = db.get(Invoice, result["invoice_id"])
    original = invoice.total_amount
    assert original == Decimal("1180.00")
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
