from calendar import monthrange
from datetime import date, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace

from sqlalchemy import select

from app.core.errors import require
from app.modules.crm.models import Course
from app.modules.enrollment.models import Enrollment
from app.modules.notifications.service import notify_learner
from app.modules.scheduling import service as slots
from app.modules.scheduling.models import Lesson
from .models import LicenceApplication, LicenceTestAttempt


def create_application(db, enrollment):
    existing = db.scalar(select(LicenceApplication).where(
        LicenceApplication.enrollment_id == enrollment.id))
    if existing:
        return existing
    require(db.get(Course, enrollment.course_id).includes_licence, "NO_LICENCE", "Course excludes licensing")
    row = LicenceApplication(enrollment_id=enrollment.id)
    db.add(row)
    db.flush()
    return row


def six_months(day):
    year, month = divmod(day.year * 12 + day.month - 1 + 6, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def lookup(db, aid, actor, lock=True):
    statement = select(LicenceApplication).where(LicenceApplication.id == aid)
    row = db.scalar(statement.with_for_update() if lock else statement)
    enrollment = db.get(Enrollment, row.enrollment_id) if row else None
    require(enrollment and (actor.role != "learner" or actor.learner_id == enrollment.learner_id),
            "NOT_FOUND", "Application not found", 404)
    return row, enrollment


def summary(row):
    today = datetime.now(slots.LOCAL).date()
    days = (row.ll_expires_on - today).days if row.ll_expires_on else None
    return {"id": row.id, "stage": row.stage, "eligible_from": row.dl_eligible_from,
            "expires_on": row.ll_expires_on, "expired": days is not None and days < 0,
            "expiry_warning": days is not None and 0 <= days <= 14}


def get_licence_summary(db, learner_id):
    row = db.scalar(select(LicenceApplication).join(Enrollment).where(
        Enrollment.learner_id == learner_id).order_by(LicenceApplication.id.desc()))
    return {"stage": row.stage} if row else None


def schedule_test(db, actor, application_id, start, key):
    app, enrollment = lookup(db, application_id, actor)
    start = slots.utc(start)
    day = start.astimezone(slots.LOCAL).date()
    request_key = sha256(f"dl:{actor.id}:{key}".encode()).hexdigest()
    prior = db.scalar(select(Lesson).where(Lesson.idempotency_key == request_key))
    if prior:
        attempt = db.scalar(select(LicenceTestAttempt).where(
            LicenceTestAttempt.licence_application_id == app.id, LicenceTestAttempt.lesson_id == prior.id))
        require(attempt and slots.utc(prior.starts_at) == start, "IDEMPOTENCY_CONFLICT", "Key already used", 409)
        return attempt
    require(app.stage in ("ll_issued", "dl_failed"), "INVALID_TRANSITION", "Test unavailable", 409)
    require(app.dl_eligible_from and app.ll_expires_on and app.dl_eligible_from <= day <= app.ll_expires_on,
            "INVALID_DATE", "Outside licence eligibility window")
    context = slots.enrollment(db, actor, enrollment.id, lock=True)
    end = start + timedelta(minutes=context.lesson_minutes)
    teachers, cars, busy = slots.choices(slots.resources(db, start, end), context, start, end)
    require(teachers and cars and not busy, "NO_SLOT", "Choose another test slot", 409)
    preferred = slots.most_used_vehicle_id(db, enrollment.id)
    request = SimpleNamespace(enrollment_id=enrollment.id, starts_at=start,
        instructor_id=teachers[0], vehicle_id=preferred if preferred in cars else cars[0])
    lesson = slots.book_lesson(db, actor, request, request_key, lesson_type="test_day")
    # The attempt owns the enrollment. Keep generic paid lesson actions out of this reservation.
    lesson.enrollment_id = None
    previous = db.scalar(select(LicenceTestAttempt.attempt_no).where(
        LicenceTestAttempt.licence_application_id == app.id, LicenceTestAttempt.test_type == "dl"
    ).order_by(LicenceTestAttempt.attempt_no.desc())) or 0
    attempt = LicenceTestAttempt(licence_application_id=app.id, test_type="dl", attempt_no=previous+1,
        test_date=day, vehicle_id=lesson.vehicle_id, lesson_id=lesson.id)
    db.add(attempt)
    app.stage = "dl_test_booked"
    db.flush()
    notify_learner(db, enrollment.learner_id, attempt.id, "test_booked", app.id)
    return attempt
