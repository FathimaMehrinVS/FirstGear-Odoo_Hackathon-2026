"""Idempotent M1 seed data; callable by the shared M3 seed runner."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.modules.billing.models import Invoice, Payment
from app.modules.billing.service import create_course_invoice
from app.modules.crm.models import Course, Enquiry
from app.modules.enrollment.models import Enrollment
from app.modules.enrollment.service import enroll
from app.modules.game.models import PracticeQuestion
from app.modules.learners.models import Learner

DATA_DIR = Path(__file__).resolve().parent / "seed_data"


def _read(name: str):
    with (DATA_DIR / name).open(encoding="utf-8") as source:
        return json.load(source)


def _with_session(db: Session | None, action):
    if db is not None:
        return action(db)
    with SessionLocal() as session:
        result = action(session)
        session.commit()
        return result


def seed_master(db: Session | None = None) -> None:
    def action(session: Session) -> None:
        for data in _read("courses.json"):
            record = session.scalar(select(Course).where(Course.code == data["code"]))
            if record is None:
                record = Course(**data)
                session.add(record)
            else:
                for key, value in data.items():
                    setattr(record, key, value)
        session.flush()
        for data in _read("questions.json"):
            record = session.scalar(select(PracticeQuestion).where(PracticeQuestion.sign_code == data["sign_code"]))
            if record is None:
                session.add(PracticeQuestion(**data))
            else:
                for key, value in data.items():
                    setattr(record, key, value)
        session.flush()
    _with_session(db, action)


def seed_history(db: Session | None = None) -> None:
    def action(session: Session) -> None:
        courses = {course.code: course for course in session.scalars(select(Course)).all()}
        learner_by_phone: dict[str, Learner] = {}
        for data in _read("learners.json"):
            values = dict(data)
            course_code = values.pop("course_code")
            if values.get("date_of_birth"):
                values["date_of_birth"] = date.fromisoformat(values["date_of_birth"])
            learner = session.scalar(select(Learner).where(Learner.phone == values["phone"]))
            if learner is None:
                learner = Learner(**values)
                session.add(learner)
                session.flush()
            learner_by_phone[learner.phone] = learner
            course = courses.get(course_code)
            if course and learner.status == "active":
                enrollment = session.scalar(select(Enrollment).where(Enrollment.learner_id == learner.id, Enrollment.course_id == course.id, Enrollment.status == "active"))
                if enrollment is None:
                    enrollment = enroll(session, learner.id, course.id, commit=False, provision_account=False)
                invoice = session.scalar(select(Invoice).where(Invoice.enrollment_id == enrollment.id).order_by(Invoice.id.desc()))
                if invoice is None:
                    invoice = create_course_invoice(session, learner, enrollment, course, commit=False)
                if learner.full_name == "Aisha Khan" and not session.scalar(select(Payment.id).where(Payment.invoice_id == invoice.id)):
                    amount = min(invoice.total_amount, Decimal("6195.00"))
                    if amount > 0:
                        payment = Payment(invoice_id=invoice.id, amount=amount, method="upi", reference_no="DEMO-UPI-001", idempotency_key=f"seed-payment-{invoice.invoice_no}")
                        session.add(payment)
                        invoice.amount_paid += amount
                        invoice.status = "paid" if invoice.amount_paid == invoice.total_amount else "partially_paid"
        session.flush()
        for data in _read("enquiries.json"):
            values = dict(data)
            course_code = values.pop("course_code")
            course = courses.get(course_code)
            values["course_id"] = course.id if course else None
            existing = session.scalar(select(Enquiry).where(Enquiry.phone == values["phone"], Enquiry.status != "converted"))
            if existing is None:
                session.add(Enquiry(**values))
        session.flush()
    _with_session(db, action)


def seed_all() -> None:
    with SessionLocal() as session:
        seed_master(session)
        seed_history(session)
        session.commit()


if __name__ == "__main__":
    seed_all()
