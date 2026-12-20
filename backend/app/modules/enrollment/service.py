from datetime import datetime
from decimal import Decimal
import re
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


def enroll(db: Session, learner_id: int, course_id: int, primary_instructor_id: int | None = None, *, commit: bool = True, provision_account: bool = True) -> Enrollment:
    learner = db.scalar(select(Learner).where(Learner.id == learner_id, Learner.deleted_at.is_(None)).with_for_update())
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
    if provision_account and learner.email and learner.user_id is None and learner.status == "active":
        from app.modules.auth.grants import provision
        account = provision(db, learner.full_name, learner.email, "learner")
        learner.email, learner.user_id = account.email, account.id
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


def credit_snapshot(db, actor, enrollment_id, lock=False):
    """Read inside the booking transaction. Only active enrollments can reserve."""
    from app.core.errors import require
    from app.modules.learners.service import get_learner
    from app.modules.scheduling.service import balance
    from app.modules.billing.gst import price_line

    row = get_enrollment(db, enrollment_id, lock=lock)
    get_learner(db, row.learner_id, actor)
    require(row.status == "active", "INVALID_TRANSITION", "Inactive enrollment", 409)
    course = db.get(Course, row.course_id)
    usage = balance(db, row)
    if course.is_per_lesson:
        kind, unit = "refresher", row.price_snapshot
    elif usage["remaining"]:
        kind, unit = "course", Decimal("0")
    else:
        kind, unit = "extra", course.extra_lesson_price
    return dict(**usage, kind=kind, price=price_line(unit, 1, course.gst_rate).total_amount)


def get_lesson_balance(db: Session, enrollment_id: int) -> LessonBalance:
    enrollment = get_enrollment(db, enrollment_id)
    total = enrollment.lessons_total or 0
    from app.modules.scheduling.service import balance
    from app.modules.billing.models import Invoice, InvoiceItem

    usage = balance(db, enrollment)
    extra = db.scalar(select(func.sum(InvoiceItem.quantity)).join(Invoice).where(
        Invoice.enrollment_id == enrollment_id, Invoice.status != "void",
        InvoiceItem.item_type == "extra_lesson")) or 0
    return LessonBalance(enrollment_id=enrollment_id, total=total, extra_lessons=extra, **usage)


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


def _conversion_identity(db, learner, values, *, apply: bool):
    """Validate contact details supplied by the CRM owner of the outer conversion transaction."""
    from app.core.errors import require
    from app.modules.auth.models import User

    require(isinstance(values, dict) and set(values) == {"full_name", "phone", "email"},
            "INVALID_PROFILE", "Provide learner full_name, phone and email", 422)
    full_name = values["full_name"].strip() if isinstance(values["full_name"], str) else ""
    email = values["email"].strip().lower() if isinstance(values["email"], str) else ""
    raw_phone = values["phone"] if isinstance(values["phone"], str) else ""
    phone = "".join(character for character in raw_phone if character.isdigit())
    if len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]
    require(2 <= len(full_name) <= 120, "INVALID_PROFILE", "Enter a valid learner name", 422)
    require(len(email) <= 160 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email),
            "INVALID_EMAIL", "Provide a valid learner email", 422)
    require(len(phone) == 10, "INVALID_PHONE", "Provide a valid Indian mobile number", 422)

    other_user = db.scalar(select(User.id).where(func.lower(User.email) == email,
        User.id != learner.user_id if learner.user_id is not None else True))
    other_learner = db.scalar(select(Learner.id).where(Learner.id != learner.id,
        Learner.deleted_at.is_(None), func.lower(Learner.email) == email))
    other_phone = db.scalar(select(Learner.id).where(Learner.id != learner.id,
        Learner.phone == phone))
    require(not other_user and not other_learner, "ACCOUNT_CONFLICT",
            "Email already belongs to another account or learner", 409)
    require(not other_phone, "DUPLICATE_LEARNER", "Phone already belongs to another learner", 409)

    linked_user = db.get(User, learner.user_id, with_for_update=True) if learner.user_id else None
    if linked_user:
        require(not linked_user.deleted_at and linked_user.role == "learner"
                and linked_user.email.strip().lower() == email,
                "ACCOUNT_CONFLICT", "Supplied email does not match the linked learner account", 409)
    if apply:
        learner.full_name, learner.phone, learner.email = full_name, phone, email
    else:
        require((learner.full_name, learner.phone, (learner.email or "").strip().lower())
                == (full_name, phone, email), "IDEMPOTENCY_CONFLICT",
                "Conversion identity differs from the original request", 409)


def activate_and_enroll(db, actor, enquiry_id, learner_id, course_id, key,
                        primary_instructor_id=None, identity=None):
    """C3. Caller owns the enquiry status change and the outer transaction."""
    from app.core.errors import require
    from app.modules.auth.models import User
    from app.modules.billing.service import create_course_invoice
    from app.modules.crm.models import Enquiry
    from app.modules.enrollment.models import ConversionReceipt
    from app.modules.licensing.service import create_application
    from app.modules.scheduling.models import Lesson

    require(actor.role == "staff", "FORBIDDEN", "Staff access required", 403)
    require(key and len(key) <= 64, "INVALID_KEY", "Provide a conversion key")
    enquiry = db.get(Enquiry, enquiry_id, with_for_update=True)
    require(enquiry and enquiry.learner_id == learner_id, "NOT_FOUND", "Prospect not found", 404)
    receipt = db.get(ConversionReceipt, enquiry_id, with_for_update=True)
    learner = db.scalar(select(Learner).where(Learner.id == learner_id,
                        Learner.deleted_at.is_(None)).with_for_update())
    require(learner, "NOT_FOUND", "Prospect not found", 404)
    if identity is not None:
        _conversion_identity(db, learner, identity, apply=receipt is None)
    request_key = f"{actor.id}:{key}"
    if receipt:
        enrollment = get_enrollment(db, receipt.enrollment_id)
        require(enrollment.course_id == course_id and enrollment.learner_id == learner_id,
                "IDEMPOTENCY_CONFLICT", "Conversion already recorded", 409)
        balance = get_lesson_balance(db, enrollment.id)
        return dict(learner_id=learner_id, enrollment_id=enrollment.id,
                    invoice_id=receipt.invoice_id,
                    licence_application_id=receipt.licence_application_id,
                    activation_state=receipt.activation_state,
                    balance=balance.model_dump())
    else:
        require(not db.scalar(select(ConversionReceipt.enquiry_id).where(
            ConversionReceipt.request_key == request_key)), "IDEMPOTENCY_CONFLICT", "Key already used", 409)
        trial_prefix = f"trial-enquiry-{enquiry_id}"
        completed = db.scalar(select(Lesson.id).where(
            Lesson.learner_id == learner_id, Lesson.lesson_type == "trial",
            (Lesson.idempotency_key == trial_prefix)
            | Lesson.idempotency_key.like(trial_prefix + "-%"),
            Lesson.status == "completed"))
        require(enquiry.status == "trial_done" and completed,
                "INVALID_TRANSITION", "Complete the assigned trial before conversion", 409)
        require(learner.email, "CONTACT_REQUIRED", "Confirm learner email before conversion")
        learner.status = "active"
        enrollment = enroll(db, learner_id, course_id, primary_instructor_id, commit=False)
        invoice = create_course_invoice(db, learner, enrollment, commit=False)
    user = db.get(User, learner.user_id)
    require(user and not user.deleted_at and user.role == "learner"
            and learner.email and user.email == learner.email.strip().lower()
            and (user.is_active or user.password_hash == "!"),
            "ACCOUNT_CONFLICT", "Verify the linked learner identity", 409)
    course = db.get(Course, course_id)
    application = create_application(db, enrollment) if course.includes_licence else None
    receipt = ConversionReceipt(
        enquiry_id=enquiry_id,
        enrollment_id=enrollment.id,
        invoice_id=invoice.id,
        licence_application_id=application.id if application else None,
        activation_state="active" if user.is_active else "pending",
        request_key=request_key,
    )
    db.add(receipt)
    db.flush()
    return dict(learner_id=learner_id, enrollment_id=enrollment.id, invoice_id=receipt.invoice_id,
                licence_application_id=application.id if application else None,
                activation_state="active" if user.is_active else "pending",
                balance=get_lesson_balance(db, enrollment.id).model_dump())
