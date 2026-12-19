from datetime import datetime, timedelta, timezone
from importlib import import_module

from sqlalchemy import func, select, text

from app.core.errors import AppError, Conflict, NotFound, require
from app.modules.auth.models import User
from app.modules.fleet import service as fleet
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.instructors.service import LOCAL, on_shift
from .models import Lesson, LessonSkillRating, Skill

UTC = timezone.utc
MINUTE = timedelta(minutes=1)


def utc(value):
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def booking_options(db, actor):
    from app.modules.crm.models import Course
    from app.modules.enrollment.models import Enrollment
    from app.modules.learners.models import Learner

    query = (
        select(Enrollment.id, Learner.full_name.label("learner"), Course.name.label("course"))
        .select_from(Enrollment)
        .join(Learner, Learner.id == Enrollment.learner_id)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Enrollment.status == "active", Learner.deleted_at.is_(None))
        .order_by(Learner.full_name, Course.name, Enrollment.id)
    )
    if actor.role == "learner":
        query = query.where(Learner.user_id == actor.id)
    return db.execute(query).mappings().all()


def enrollment(db, actor, eid, lock=False):
    sql = """SELECT e.*, c.lesson_minutes, c.vehicle_type, c.is_per_lesson,
             l.user_id, l.prefers_female_instructor
             FROM enrollments e JOIN courses c ON c.id=e.course_id
             JOIN learners l ON l.id=e.learner_id WHERE e.id=:eid AND l.deleted_at IS NULL"""
    if lock and db.bind.dialect.name == "postgresql":
        sql += " FOR UPDATE OF e"
    row = db.execute(text(sql), {"eid": eid}).first()
    if not row or (actor.role == "learner" and actor.id != row.user_id):
        raise NotFound()
    require(row.status == "active", "INVALID_TRANSITION", "Inactive enrollment", 409)
    return row


def resources(db, start, end, exclude=None):
    instructors = db.scalars(select(Instructor).join(User).where(
        User.is_active, User.deleted_at.is_(None), User.role == "instructor",
        Instructor.is_active, Instructor.deleted_at.is_(None))).all()
    vehicles = db.execute(text("SELECT id, vehicle_type, status FROM vehicles WHERE deleted_at IS NULL")).all()
    absent = db.scalars(select(InstructorAbsence).where(
        InstructorAbsence.starts_at < end, InstructorAbsence.ends_at > start)).all()
    busy = db.scalars(select(Lesson).where(
        Lesson.status.in_(["scheduled", "completed"]), Lesson.id != exclude,
        Lesson.starts_at < end, Lesson.ends_at > start)).all()
    return instructors, vehicles, absent, busy


def overlaps(row, start, end):
    return utc(row.starts_at) < end and utc(row.ends_at) > start


def choices(pool, enr, start, end):
    instructors, vehicles, absent, busy = pool
    clashes = [r for r in busy if overlaps(r, start, end)]
    blocked = {r.instructor_id for r in clashes}
    blocked.update(a.instructor_id for a in absent if overlaps(a, start, end))
    teachers = [i for i in instructors if i.id not in blocked and on_shift(i.shift, start, end)
                and getattr(i, "can_teach_" + enr.vehicle_type)]
    teachers.sort(key=lambda i: (bool(enr.prefers_female_instructor) and i.gender != "female", i.id))
    taken = {r.vehicle_id for r in clashes}
    cars = sorted(v.id for v in vehicles if v.status == "active" and v.vehicle_type == enr.vehicle_type
                  and v.id not in taken)
    return [i.id for i in teachers], cars, any(r.learner_id == enr.learner_id for r in clashes)


def get_availability(db, actor, eid, day):
    enr = enrollment(db, actor, eid)
    start = datetime(day.year, day.month, day.day, 6, tzinfo=LOCAL)
    close = start.replace(hour=20)
    pool = resources(db, utc(start), utc(close))
    slots = []
    while start + MINUTE * enr.lesson_minutes <= close:
        end = start + MINUTE * enr.lesson_minutes
        if start > datetime.now(UTC):
            teachers, cars, busy = choices(pool, enr, start, end)
            if teachers and cars and not busy:
                slots.append(dict(starts_at=start, instructor_ids=teachers, vehicle_ids=cars))
        start += 15 * MINUTE
    return slots


def validate(db, enr, req, exclude=None):
    start = utc(req.starts_at)
    end = start + MINUTE * enr.lesson_minutes
    require(start > datetime.now(UTC) and on_shift("both", start, end)
            and not (start.minute % 15 or start.second or start.microsecond),
            "OUTSIDE_HOURS", "Choose a future 15-minute slot between 06:00 and 20:00")
    db.scalar(select(Instructor).where(Instructor.id == req.instructor_id).with_for_update())
    try:
        vehicle = fleet.get_vehicle(db, req.vehicle_id, lock=True)
    except NotFound:
        raise Conflict("VEHICLE_UNAVAILABLE", "Vehicle unavailable") from None
    require(vehicle.status == "active", "VEHICLE_UNAVAILABLE", "Vehicle unavailable", 409)
    require(vehicle.vehicle_type == enr.vehicle_type, "VEHICLE_TYPE_MISMATCH", "Wrong vehicle type")
    pool = resources(db, start, end, exclude)
    teacher = next((i for i in pool[0] if i.id == req.instructor_id), None)
    require(teacher and getattr(teacher, "can_teach_" + enr.vehicle_type),
            "INVALID_INSTRUCTOR", "Instructor unavailable or unqualified")
    require(on_shift(teacher.shift, start, end), "OUTSIDE_SHIFT", "Outside instructor shift")
    teachers, _, busy = choices(pool, enr, start, end)
    require(req.instructor_id in teachers, "INSTRUCTOR_BUSY", "Instructor busy", 409)
    free = fleet.find_free_vehicles(db, enr.vehicle_type, start, end, exclude)
    require(any(v.id == req.vehicle_id for v in free), "VEHICLE_BUSY", "Vehicle busy", 409)
    require(not busy, "LEARNER_BUSY", "Learner busy", 409)
    return start, end
def balance(db, enr):
    states = db.scalars(select(Lesson.status).where(
        Lesson.enrollment_id == enr.id, Lesson.lesson_type == "course")).all()
    consumed = sum(s in ("completed", "late_cancelled", "no_show") for s in states)
    booked = states.count("scheduled")
    return dict(consumed=consumed, booked=booked, remaining=max(0, (enr.lessons_total or 0) - consumed - booked))


def billing(action, db, enr, lesson):
    try:
        module = import_module("app.modules.billing.service")
    except ModuleNotFoundError:
        raise AppError(503, "BILLING_UNAVAILABLE", "Billing integration required") from None
    getattr(module, action)(db, enr, lesson)


def book_lesson(db, actor, req, idempotency_key, lesson_type=None):
    enr = enrollment(db, actor, req.enrollment_id, lock=True)
    existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == idempotency_key))
    if existing:
        if (existing.created_by, existing.enrollment_id, existing.instructor_id, existing.vehicle_id,
            utc(existing.starts_at)) == (actor.id, enr.id, req.instructor_id, req.vehicle_id, utc(req.starts_at)):
            return existing
        raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used")
    start, end = validate(db, enr, req)
    kind = lesson_type or ("refresher" if enr.is_per_lesson else
                           "course" if balance(db, enr)["remaining"] else "extra")
    row = Lesson(enrollment_id=enr.id, learner_id=enr.learner_id, instructor_id=req.instructor_id,
                 vehicle_id=req.vehicle_id, starts_at=start, ends_at=end, lesson_type=kind,
                 created_by=actor.id, idempotency_key=idempotency_key)
    db.add(row)
    db.flush()
    if kind in ("extra", "refresher"):
        billing("add_lesson_charge", db, enr, row)
    return row



def book_trial(db, actor, learner, course, starts_at, idempotency_key, pickup_address=None):
    """Reserve a prospect trial using the same resource validation as paid lessons."""
    from types import SimpleNamespace
    existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == idempotency_key))
    if existing:
        if existing.learner_id == learner.id and existing.lesson_type == "trial" and utc(existing.starts_at) == utc(starts_at):
            return existing
        raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used")
    context = SimpleNamespace(learner_id=learner.id, vehicle_type=course.vehicle_type,
                              lesson_minutes=min(course.lesson_minutes, 30),
                              prefers_female_instructor=learner.prefers_female_instructor)
    start = utc(starts_at)
    end = start + MINUTE * context.lesson_minutes
    teachers, vehicles, busy = choices(resources(db, start, end), context, start, end)
    require(not busy, "LEARNER_BUSY", "Learner busy", 409)
    require(teachers and vehicles, "NO_TRIAL_SLOT", "No instructor and vehicle are available for this trial time", 409)
    request = SimpleNamespace(starts_at=start, instructor_id=teachers[0], vehicle_id=vehicles[0])
    start, end = validate(db, context, request)
    row = Lesson(learner_id=learner.id, enrollment_id=None, instructor_id=request.instructor_id,
                 vehicle_id=request.vehicle_id, starts_at=start, ends_at=end, lesson_type="trial",
                 created_by=actor.id, idempotency_key=idempotency_key,
                 is_pickup=bool(pickup_address), pickup_address=pickup_address)
    db.add(row)
    db.flush()
    return row


def view(row):
    return {**{field: getattr(row, field) for field in (
        "id", "enrollment_id", "learner_id", "instructor_id", "vehicle_id",
        "lesson_type", "status", "version", "needs_attention")},
        "starts_at": utc(row.starts_at), "ends_at": utc(row.ends_at)}
def scheduled(db, actor, lid, *, allow_trial=False):
    row = db.scalar(select(Lesson).where(Lesson.id == lid).with_for_update())
    if not row:
        raise NotFound()
    enquiry = None
    if allow_trial and row.lesson_type == "trial" and row.enrollment_id is None:
        # A CRM prospect has no enrollment until after the trial is complete.
        from app.modules.crm.models import Course, Enquiry

        enquiry = db.scalar(select(Enquiry).where(
            Enquiry.learner_id == row.learner_id
        ).with_for_update())
        if not enquiry or row.idempotency_key != f"trial-enquiry-{enquiry.id}":
            raise NotFound()
        require(enquiry.status in ("trial_scheduled", "trial_done", "converted"),
                "INVALID_TRANSITION", "Trial is no longer active", 409)
        enr = db.get(Course, enquiry.course_id)
        if not enr:
            raise NotFound("Trial course missing")
    else:
        enr = enrollment(db, actor, row.enrollment_id, lock=True)
    require(row.status == "scheduled", "INVALID_TRANSITION", "Lesson already closed", 409)
    return row, enr, enquiry


def cancel_lesson(db, actor, lid, reason, now=None):
    row, enr, _ = scheduled(db, actor, lid)
    now = now or datetime.now(UTC)
    require(utc(row.starts_at) > now, "INVALID_TRANSITION", "Lesson already started", 409)
    late = utc(row.starts_at) - now < timedelta(hours=3)
    row.status = "late_cancelled" if late else "cancelled"
    row.cancelled_at, row.cancel_reason = now, reason
    row.version += 1
    if not late and row.lesson_type in ("extra", "refresher"):
        billing("void_lesson_charge", db, enr, row)
    return row


def reschedule_lesson(db, actor, lid, req):
    row, enr, _ = scheduled(db, actor, lid)
    require(row.version == req.version, "STALE_VERSION", "Refresh before moving", 409)
    require(utc(row.starts_at) - datetime.now(UTC) >= timedelta(hours=3),
            "INVALID_TRANSITION", "Too late to move this lesson", 409)
    row.starts_at, row.ends_at = validate(db, enr, req, row.id)
    row.vehicle_id, row.instructor_id = req.vehicle_id, req.instructor_id
    row.needs_attention = False
    row.version += 1
    return row


def lessons(db, actor, day=None, instructor_id=None, vehicle_id=None, learner_id=None):
    query = select(Lesson)
    if actor.role == "learner":
        query = query.where(Lesson.learner_id == text("(SELECT id FROM learners WHERE user_id=:uid)")).params(uid=actor.id)
    if actor.role == "instructor":
        query = query.where(Lesson.instructor_id.in_(select(Instructor.id).where(Instructor.user_id == actor.id)))
    for column, value in ((Lesson.instructor_id, instructor_id), (Lesson.vehicle_id, vehicle_id),
                          (Lesson.learner_id, learner_id)):
        if value is not None:
            query = query.where(column == value)
    if day:
        start = datetime(day.year, day.month, day.day, tzinfo=LOCAL)
        query = query.where(Lesson.starts_at >= utc(start), Lesson.starts_at < utc(start + timedelta(days=1)))
    return [view(row) for row in db.scalars(query.order_by(Lesson.starts_at))]
def finish(db, actor, lid, body=None, now=None):
    row, enr, enquiry = scheduled(db, actor, lid, allow_trial=True)
    teacher = db.get(Instructor, row.instructor_id)
    require(teacher.user_id == actor.id and teacher.is_active and not teacher.deleted_at,
            "FORBIDDEN", "Only the assigned instructor can close a lesson", 403)
    require(utc(row.starts_at) <= (now or datetime.now(UTC)), "INVALID_TRANSITION", "Lesson has not started", 409)
    if body:
        for skill_id, rating in body.ratings.items():
            skill = db.get(Skill, skill_id)
            require(skill and skill.vehicle_type == enr.vehicle_type,
                    "INVALID_SKILL", "Choose a skill for this vehicle")
            db.add(LessonSkillRating(lesson_id=lid, skill_id=skill_id, rating=rating))
        row.instructor_remarks = body.remarks
    if enquiry is not None:
        if body and enquiry.status == "trial_scheduled":
            enquiry.status = "trial_done"
        if not body:
            require(enquiry.status == "trial_scheduled", "INVALID_TRANSITION",
                    "CRM already recorded trial completion", 409)
    row.status = "completed" if body else "no_show"
    row.version += 1
    return row


def get_progress(db, actor, learner_id):
    if actor.role == "learner" and not db.scalar(text(
        "SELECT 1 FROM learners WHERE user_id=:uid AND id=:lid"), {"uid": actor.id, "lid": learner_id}):
        raise NotFound()
    if actor.role == "instructor":
        assigned = select(Lesson.id).join(Instructor).where(
            Lesson.learner_id == learner_id, Instructor.user_id == actor.id,
            Instructor.is_active, Instructor.deleted_at.is_(None)
        ).limit(1)
        if db.scalar(assigned) is None:
            raise NotFound()
    query = (select(Lesson, Skill, LessonSkillRating.rating)
             .join(LessonSkillRating, Lesson.id == LessonSkillRating.lesson_id)
             .join(Skill, LessonSkillRating.skill_id == Skill.id)
             .where(Lesson.learner_id == learner_id, Lesson.status == "completed")
             .order_by(Lesson.starts_at, Lesson.id))
    history = {}
    for lesson, skill, rating in db.execute(query):
        previous = history.get(skill.id, {}).get("rating")
        history[skill.id] = dict(skill_id=skill.id, name=skill.name, rating=rating,
                                 trend=rating - previous if previous else None,
                                 remarks=lesson.instructor_remarks, date=utc(lesson.starts_at))
    return list(history.values())
def add_absence(db, instructor_id, start, end, reason=None):
    start, end = utc(start), utc(end)
    require(end > start, "VALIDATION_ERROR", "End must follow start")
    if not db.scalar(select(Instructor).where(Instructor.id == instructor_id).with_for_update()):
        raise NotFound()
    db.add(InstructorAbsence(instructor_id=instructor_id, starts_at=start, ends_at=end, reason=reason))
    db.flush()
    affected = db.scalars(select(Lesson).where(
        Lesson.instructor_id == instructor_id, Lesson.status == "scheduled",
        Lesson.starts_at < end, Lesson.ends_at > start, Lesson.ends_at > datetime.now(UTC)
    ).order_by(Lesson.starts_at).with_for_update()).all()
    moved, flagged = [], []
    for row in affected:
        a, b = utc(row.starts_at), utc(row.ends_at)
        info = db.execute(text("""SELECT l.id AS learner_id, l.prefers_female_instructor,
            v.vehicle_type FROM learners l JOIN vehicles v ON v.id=:vid WHERE l.id=:lid"""),
            {"vid": row.vehicle_id, "lid": row.learner_id}).first()
        candidates = choices(resources(db, a, b, row.id), info, a, b)[0] if info else []
        row.needs_attention = True
        for candidate in candidates:
            locked = db.scalar(select(Instructor).where(Instructor.id == candidate)
                               .with_for_update(skip_locked=True))
            if locked and candidate in choices(resources(db, a, b, row.id), info, a, b)[0]:
                row.instructor_id = candidate
                row.needs_attention = False
                break
        row.version += 1
        db.flush()
        (flagged if row.needs_attention else moved).append(row.id)
    return {"reassigned": moved, "needs_attention": flagged}


def most_used_vehicle_id(db, enrollment_id):
    return db.scalar(select(Lesson.vehicle_id).where(
        Lesson.enrollment_id == enrollment_id, Lesson.status == "completed",
        Lesson.vehicle_id.is_not(None)).group_by(Lesson.vehicle_id)
        .order_by(func.count().desc(), Lesson.vehicle_id).limit(1))


def get_lesson_stats(db, start, end):
    start, end = utc(start), utc(end)
    rows = db.scalars(select(Lesson).where(Lesson.starts_at >= start, Lesson.starts_at < end))
    hours = {}
    for row in rows:
        if row.status == "completed":
            hours[row.instructor_id] = hours.get(row.instructor_id, 0) + (row.ends_at - row.starts_at).total_seconds() / 3600
    return {"instructor_hours": hours}
