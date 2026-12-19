from datetime import datetime, timedelta
from decimal import Decimal
import secrets
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.crm.models import Course, Enquiry
from app.modules.crm.schemas import ConvertRequest, EnquiryCreate, EnquiryUpdate, TrialRequest
from app.modules.enrollment.models import Enrollment
from app.modules.learners.models import Learner
from app.modules.billing.models import Invoice

ALLOWED_TRANSITIONS = {
    "new": {"contacted", "lost"},
    "contacted": {"trial_scheduled", "lost"},
    "trial_scheduled": {"trial_done", "lost"},
    "trial_done": {"converted", "lost"},
    "converted": set(),
    "lost": set(),
}


def _error(status: int, code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status, code, message, details)


def get_course(db: Session, course_id: int) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id, Course.is_active.is_(True)))
    if course is None:
        raise _error(404, "NOT_FOUND", "Course was not found.")
    return course


def list_courses(db: Session) -> list[Course]:
    return list(db.scalars(select(Course).where(Course.is_active.is_(True)).order_by(Course.name)).all())


def create_enquiry(db: Session, body: EnquiryCreate, actor=None) -> Enquiry:
    if body.course_id is not None:
        get_course(db, body.course_id)
    enquiry = Enquiry(**body.model_dump(), created_by=getattr(actor, "id", None))
    db.add(enquiry)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def list_enquiries(db: Session, status: str | None = None, source: str | None = None, search: str | None = None, offset: int = 0, limit: int = 50) -> dict:
    statement = select(Enquiry)
    if status:
        statement = statement.where(Enquiry.status == status)
    if source:
        statement = statement.where(Enquiry.source == source)
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Enquiry.full_name.ilike(term), Enquiry.phone.ilike(term)))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    items = list(db.scalars(statement.order_by(Enquiry.created_at.desc()).offset(offset).limit(limit)).all())
    return {"items": items, "total": total}


def front_office_summary(db: Session) -> dict:
    """Return live, school-local overview totals and the latest enquiry activity."""
    from app.modules.scheduling.models import Lesson
    from app.modules.billing.service import get_revenue_summary

    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    next_week = week_start + timedelta(days=7)

    enquiries_this_month = db.scalar(
        select(func.count(Enquiry.id)).where(Enquiry.created_at >= month_start)
    ) or 0
    trials_this_week = db.scalar(
        select(func.count(Lesson.id)).where(
            Lesson.lesson_type == "trial", Lesson.status == "scheduled",
            Lesson.starts_at >= week_start, Lesson.starts_at < next_week,
        )
    ) or 0
    dues = db.execute(
        select(func.coalesce(func.sum(Invoice.total_amount - Invoice.amount_paid), 0),
               func.count(func.distinct(Invoice.learner_id)))
        .where(Invoice.status.in__(("unpaid", "partially_paid")), Invoice.total_amount > Invoice.amount_paid)
    ).one()
    trial_at = (
        select(Lesson.starts_at)
        .where(Lesson.learner_id == Enquiry.learner_id, Lesson.lesson_type == "trial", Lesson.status == "scheduled")
        .order_by(Lesson.starts_at)
        .limit(1)
        .scalar_subquery()
    )
    recent = db.execute(
        select(Enquiry, Course.name, trial_at.label("trial_at"))
        .outerjoin(Course, Course.id == Enquiry.course_id)
        .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
        .limit(5)
    ).all()
    revenue = get_revenue_summary(db, start=month_start.date(), end=now.date())
    return {
        "enquiries_this_month": int(enquiries_this_month),
        "trials_this_week": int(trials_this_week),
        "outstanding_total": Decimal(dues[0] or 0),
        "learners_with_dues": int(dues[1] or 0),
        "collected_this_month": revenue["total"],
        "recent_enquiries": [
            {"id": row.id, "full_name": row.full_name, "phone": row.phone,
             "course": course_name, "source": row.source, "status": row.status,
             "created_at": row.created_at, "trial_at": scheduled_trial}
            for row, course_name, scheduled_trial in recent
        ],
    }


def update_enquiry(db: Session, enquiry_id: int, changes: dict) -> Enquiry:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    requested_status = changes.get("status")
    if requested_status and requested_status != enquiry.status and requested_status not in ALLOWED_TRANSITIONS[enquiry.status]:
        raise _error(409, "INVALID_TRANSITION", f"Cannot change enquiry from {enquiry.status} to {requested_status}.")
    if requested_status == "lost" and not (changes.get("lost_reason") or enquiry.lost_reason):
        raise _error(422, "VALIDATION_ERROR", "A reason is required when marking an enquiry lost.")
    if requested_status == "converted":
        raise _error(409, "INVALID_TRANSITION", "Use the convert endpoint to enroll this learner.")
    for key, value in changes.items():
        if key in {"full_name", "phone", "source", "course_id", "has_learner_licence", "preferred_time", "pickup_address", "wants_trial", "follow_up_on", "lost_reason", "notes", "status"}:
            setattr(enquiry, key, value)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def book_trial(db: Session, enquiry_id: int, body: TrialRequest, actor=None) -> dict:
    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    if enquiry.status not in {"new", "contacted"}:
        raise _error(409, "INVALID_TRANSITION", "This enquiry is not ready for a trial booking.")
    if body.starts_at.tzinfo is None:
        raise _error(422, "VALIDATION_ERROR", "Trial start time must include a timezone.")
    learner = db.scalar(select(Learner).where(Learner.phone == enquiry.phone, Learner.deleted_at.is_(None)))
    if learner and learner.status != "prospect":
        raise _error(409, "DUPLICATE_LEARNER", "A learner with this phone number already exists.", {"learner_id": learner.id})
    if learner is None:
        learner = Learner(full_name=enquiry.full_name, phone=enquiry.phone, date_of_birth=body.date_of_birth, pickup_address=body.pickup_address or enquiry.pickup_address, prefers_female_instructor=body.prefers_female_instructor, status="prospect")
        db.add(learner)
        db.flush()
    enquiry.learner_id = learner.id
    enquiry.wants_trial = True
    enquiry.status = "trial_scheduled"
    if enquiry.course_id is None:
        raise _error(422, "VALIDATION_ERROR", "Choose a course before booking a trial.")
    course = get_course(db, enquiry.course_id)
    if body.date_of_birth is not None:
        learner.date_of_birth = body.date_of_birth
    learner.prefers_female_instructor = body.prefers_female_instructor
    learner.pickup_address = body.pickup_address or enquiry.pickup_address
    if course.vehicle_type == "car":
        if learner.date_of_birth is None:
            raise _error(422, "VALIDATION_ERROR", "Date of birth is required for a car trial.")
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        born = learner.date_of_birth
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        if age < course.min_age:
            raise _error(422, "UNDER_AGE", f"This trial requires age {course.min_age} or older.")
    from app.modules.scheduling.service import book_trial as schedule_trial
    try:
        lesson = schedule_trial(db, actor, learner, course, body.starts_at,
                                f"trial-enquiry-{enquiry.id}", learner.pickup_address)
        db.commit()
        db.refresh(enquiry)
    except Exception:
        db.rollback()
        raise
    return {"enquiry_id": enquiry.id, "status": enquiry.status, "learner_id": learner.id, "lesson_id": lesson.id}


def convert_enquiry(db: Session, enquiry_id: int, body: ConvertRequest, actor=None) -> dict:
    from app.modules.billing.models import Invoice
    from app.modules.billing.service import create_course_invoice
    from app.modules.enrollment.service import enroll, get_lesson_balance

    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    if enquiry.status == "converted" and enquiry.learner_id is not None:
        learner = db.get(Learner, enquiry.learner_id)
        enrollment = db.scalar(select(Enrollment).where(Enrollment.learner_id == learner.id, Enrollment.status == "active").order_by(Enrollment.id.desc())) if learner else None
        invoice = db.scalar(select(Invoice).where(Invoice.enrollment_id == enrollment.id).order_by(Invoice.id.desc())) if enrollment else None
        if learner and enrollment and invoice:
            balance = get_lesson_balance(db, enrollment.id)
            return {"learner_id": learner.id, "enrollment_id": enrollment.id, "invoice_id": invoice.id, "licence_application_id": None, "parent_token": learner.parent_access_token, "balance": {"total": balance.total, "consumed": balance.consumed, "booked": balance.booked, "remaining": balance.remaining}}
    if enquiry.status != "trial_done":
        raise _error(409, "INVALID_TRANSITION", "Complete the trial before converting this enquiry.")
    learner = db.get(Learner, enquiry.learner_id) if enquiry.learner_id else None
    if learner is None:
        learner = db.scalar(select(Learner).where(Learner.phone == enquiry.phone, Learner.deleted_at.is_(None)))
    if learner is None:
        raise _error(409, "INVALID_TRANSITION", "A trial learner record is required before conversion.")
    course_id = body.course_id or enquiry.course_id
    if course_id is None:
        raise _error(422, "VALIDATION_ERROR", "Choose a course before converting the enquiry.")
    course = get_course(db, course_id)
    try:
        learner.full_name = enquiry.full_name
        learner.status = "active"
        learner.parent_access_token = learner.parent_access_token or secrets.token_urlsafe(32)
        if enquiry.pickup_address and not learner.pickup_address:
            learner.pickup_address = enquiry.pickup_address
        enrollment = enroll(db, learner.id, course.id, body.primary_instructor_id, commit=False)
        invoice = create_course_invoice(db, learner, enrollment, course, commit=False)
        licence_application_id = None
        if course.includes_licence:
            try:
                from app.modules.licensing.service import create_application
            except ImportError as exc:
                raise _error(503, "LICENSING_UNAVAILABLE", "Licence enrollment is waiting for the Compliance module.") from exc
            application = create_application(db, enrollment)
            licence_application_id = application.id
        enquiry.learner_id = learner.id
        enquiry.status = "converted"
        db.flush()
        db.commit()
        balance = get_lesson_balance(db, enrollment.id)
        return {"learner_id": learner.id, "enrollment_id": enrollment.id, "invoice_id": invoice.id, "licence_application_id": licence_application_id, "parent_token": learner.parent_access_token, "balance": {"total": balance.total, "consumed": balance.consumed, "booked": balance.booked, "remaining": balance.remaining}}
    except Exception:
        db.rollback()
        raise
