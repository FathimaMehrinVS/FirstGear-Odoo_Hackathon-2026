from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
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
    from app.core.errors import require
    require(actor is not None and actor.role == "staff", "FORBIDDEN", "Staff access required", 403)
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
        statement = statement.where(or_(Enquiry.full_name.ilike(term), Enquiry.phone.ilike(term), Enquiry.email.ilike(term)))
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
        .where(Invoice.status.in_(("unpaid", "partially_paid")), Invoice.total_amount > Invoice.amount_paid)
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


def update_enquiry(db: Session, enquiry_id: int, changes: dict, actor=None) -> Enquiry:
    from app.core.errors import require
    require(actor is not None and actor.role == "staff", "FORBIDDEN", "Staff access required", 403)
    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    allowed_fields = {"full_name", "phone", "email", "source", "preferred_time", "follow_up_on",
                      "lost_reason", "notes", "status"}
    if set(changes) - allowed_fields:
        raise _error(422, "VALIDATION_ERROR", "Only contact, follow-up, and lost fields can be edited.")
    requested_status = changes.get("status")
    if requested_status is not None and requested_status not in {"contacted", "lost"}:
        raise _error(409, "INVALID_TRANSITION", "Use trial booking or instructor completion to advance this enquiry.")
    if requested_status and requested_status != enquiry.status and requested_status not in ALLOWED_TRANSITIONS[enquiry.status]:
        raise _error(409, "INVALID_TRANSITION", f"Cannot change enquiry from {enquiry.status} to {requested_status}.")
    lost_reason = changes.get("lost_reason", enquiry.lost_reason)
    if requested_status == "lost" and not (lost_reason and lost_reason.strip()):
        raise _error(422, "VALIDATION_ERROR", "A reason is required when marking an enquiry lost.")
    if "email" in changes and enquiry.learner_id is not None:
        learner = db.scalar(select(Learner).where(Learner.id == enquiry.learner_id,
            Learner.deleted_at.is_(None)).with_for_update())
        if learner and learner.user_id:
            raise _error(409, "ACCOUNT_CONFLICT", "Use account recovery to change a linked login email.")
        if learner:
            learner.email = changes["email"]
    for key, value in changes.items():
        setattr(enquiry, key, value)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def book_trial(db: Session, enquiry_id: int, body: TrialRequest, actor=None, idempotency_key: str | None = None) -> dict:
    from app.core.errors import require
    from app.modules.scheduling.models import Lesson
    from app.modules.scheduling.service import utc

    require(actor is not None and actor.role == "staff", "FORBIDDEN", "Staff access required", 403)

    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    attempt = idempotency_key or secrets.token_urlsafe(24)
    trial_key = f"trial-enquiry-{enquiry.id}-{sha256(attempt.encode()).hexdigest()[:32]}"
    previous = db.scalar(select(Lesson).where(Lesson.idempotency_key == trial_key))
    if previous is not None:
        matches_attempt = (enquiry.status == "trial_scheduled"
                           and enquiry.learner_id == previous.learner_id
                           and previous.lesson_type == "trial"
                           and previous.status == "scheduled"
                           and utc(previous.starts_at) == utc(body.starts_at))
        if not matches_attempt:
            raise _error(409, "IDEMPOTENCY_CONFLICT", "This trial key belongs to a different or closed attempt.")
        return {"enquiry_id": enquiry.id, "status": enquiry.status,
                "learner_id": previous.learner_id, "lesson_id": previous.id}
    if enquiry.status not in {"new", "contacted"}:
        raise _error(409, "INVALID_TRANSITION", "This enquiry is not ready for a trial booking.")
    if body.starts_at.tzinfo is None:
        raise _error(422, "VALIDATION_ERROR", "Trial start time must include a timezone.")
    learner = db.scalar(select(Learner).where(Learner.phone == enquiry.phone, Learner.deleted_at.is_(None)))
    if learner and learner.status != "prospect":
        raise _error(409, "DUPLICATE_LEARNER", "A learner with this phone number already exists.", {"learner_id": learner.id})
    if learner is None:
        learner = Learner(full_name=enquiry.full_name, phone=enquiry.phone, email=enquiry.email,
            date_of_birth=body.date_of_birth, pickup_address=body.pickup_address or enquiry.pickup_address,
            prefers_female_instructor=body.prefers_female_instructor, status="prospect")
        db.add(learner)
        db.flush()
    enquiry.learner_id = learner.id
    if enquiry.email and learner.email and enquiry.email.strip().lower() != learner.email.strip().lower():
        raise _error(409, "ACCOUNT_CONFLICT", "Enquiry email differs from linked prospect email.")
    if enquiry.email and not learner.email:
        learner.email = enquiry.email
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
                                trial_key, learner.pickup_address)
        db.commit()
        db.refresh(enquiry)
    except Exception:
        db.rollback()
        raise
    return {"enquiry_id": enquiry.id, "status": enquiry.status, "learner_id": learner.id, "lesson_id": lesson.id}


def convert_enquiry(db: Session, enquiry_id: int, body: ConvertRequest, actor=None) -> dict:
    from app.core.errors import require
    from app.modules.enrollment.service import activate_and_enroll

    require(actor is not None and actor.role == "staff", "FORBIDDEN", "Staff access required", 403)

    enquiry = db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if enquiry is None:
        raise _error(404, "NOT_FOUND", "Enquiry was not found.")
    course_id = body.course_id or enquiry.course_id
    if course_id is None:
        raise _error(422, "VALIDATION_ERROR", "Choose a course before converting the enquiry.")
    if enquiry.learner_id is None:
        raise _error(409, "INVALID_TRANSITION", "A linked trial learner is required before conversion.")
    get_course(db, course_id)
    learner = db.scalar(select(Learner).where(Learner.id == enquiry.learner_id,
        Learner.deleted_at.is_(None)).with_for_update())
    if learner is None:
        raise _error(404, "NOT_FOUND", "Linked prospect was not found.")
    identity = {
        "full_name": body.full_name or enquiry.full_name,
        "phone": body.phone or enquiry.phone,
        "email": body.email or enquiry.email or learner.email,
    }
    if not identity["email"]:
        raise _error(422, "CONTACT_REQUIRED", "Confirm learner email before conversion.")
    try:
        result = activate_and_enroll(
            db, actor, enquiry.id, enquiry.learner_id, course_id,
            key=f"enquiry-conversion-{enquiry.id}",
            primary_instructor_id=body.primary_instructor_id,
            identity=identity,
        )
        enquiry.full_name = identity["full_name"].strip()
        enquiry.phone = identity["phone"]
        enquiry.email = identity["email"].strip().lower()
        enquiry.status = "converted"
        db.flush()
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
