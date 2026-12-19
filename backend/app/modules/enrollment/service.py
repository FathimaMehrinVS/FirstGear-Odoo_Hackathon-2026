from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.crm.models import Course
from app.modules.enrollment.models import Enrollment
from app.modules.enrollment.schemas import LessonBalance
from app.modules.learners.models import Learner


def _error(status: int, code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status, code, message, details)


def list_courses(db: Session) -> list[Course]:
    return list(db.scalars(select(Course).where(Course.is_active.is_(True)).order_by(Course.name)).all())


def get_enrollment(db: Session, enrollment_id: int, lock: bool = False) -> Enrollment:
    statement = select(Enrollment).where(Enrollment.id == enrollment_id)
    if lock:
        statement = statement.with_for_update()
    enrollment = db.scalar(statement)
    if enrollment is None:
        raise _error(404, "NOT_FOUND", "Enrollment was not found.")
    return enrollment


def enroll(db: Session, learner_id: int, course_id: int, primary_instructor_id: int | None = None, *, commit: bool = True) -> Enrollment:
    learner = db.scalar(select(Learner).where(Learner.id == learner_id, Learner.deleted_at.is_(None)))
    course = db.scalar(select(Course).where(Course.id == course_id, Course.is_active.is_(True)))
    if learner is None or course is None:
        raise _error(404, "NOT_FOUND", "Learner or course was not found.")
    if course.vehicle_type == "car" and course.min_age:
        if learner.date_of_birth is None:
            raise _error(422, "UNDER_AGE", "Date of birth is required for a car course.")
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        age = today.year - learner.date_of_birth.year - ((today.month, today.day) < (learner.date_of_birth.month, learner.date_of_birth.day))
        if age < course.min_age:
            raise _error(422, "UNDER_AGE", f"This course requires age {course.min_age} or older.")
    if db.scalar(select(Enrollment.id).where(Enrollment.learner_id == learner_id, Enrollment.course_id == course_id, Enrollment.status == "active")):
        raise _error(409, "INVALID_TRANSITION", "This learner already has an active enrollment for the course.")
    enrollment = Enrollment(learner_id=learner_id, course_id=course_id, status="active", lessons_total=course.lesson_count, price_snapshot=Decimal(course.price), primary_instructor_id=primary_instructor_id)
    db.add(enrollment)
    try:
        db.flush()
        if commit:
            db.commit()
            db.refresh(enrollment)
    except IntegrityError as exc:
        db.rollback()
        raise _error(409, "INVALID_TRANSITION", "An active enrollment for this learner and course already exists.") from exc
    return enrollment


def get_lesson_balance(db: Session, enrollment_id: int) -> LessonBalance:
    enrollment = get_enrollment(db, enrollment_id)
    total = enrollment.lessons_total or 0
    try:
        from app.modules.scheduling.models import Lesson
        counts = dict(db.execute(select(Lesson.status, func.count()).where(Lesson.enrollment_id == enrollment_id).group_by(Lesson.status)).all())
        consumed = sum(counts.get(state, 0) for state in ("completed", "no_show", "late_cancelled"))
        booked = counts.get("scheduled", 0)
    except (ImportError, AttributeError):
        consumed, booked = 0, 0
    extra = 0
    try:
        from app.modules.billing.models import Invoice, InvoiceItem
        extra = db.scalar(select(func.coalesce(func.sum(InvoiceItem.quantity), 0)).join(Invoice, Invoice.id == InvoiceItem.invoice_id).where(Invoice.enrollment_id == enrollment_id, InvoiceItem.item_type == "extra_lesson")) or 0
    except (ImportError, AttributeError):
        pass
    return LessonBalance(enrollment_id=enrollment_id, total=total, consumed=consumed, booked=booked, remaining=max(0, total - consumed - booked), extra_lessons=extra)


def sign_enrollment(db: Session, enrollment_id: int, signed_name: str, actor=None) -> Enrollment:
    enrollment = get_enrollment(db, enrollment_id, lock=True)
    if actor is not None and getattr(actor, "role", None) == "learner" and getattr(actor, "learner_id", None) != enrollment.learner_id:
        raise _error(404, "NOT_FOUND", "Enrollment was not found.")
    if enrollment.status != "active":
        raise _error(409, "INVALID_TRANSITION", "Only active enrollments can be signed.")
    enrollment.signed_name = signed_name.strip()
    enrollment.signed_at = datetime.now(ZoneInfo("UTC"))
    db.commit()
    db.refresh(enrollment)
    return enrollment
