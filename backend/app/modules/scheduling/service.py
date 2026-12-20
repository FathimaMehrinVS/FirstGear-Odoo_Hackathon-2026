from datetime import datetime, timedelta, timezone
from importlib import import_module

from sqlalchemy import func, inspect, select, text

from app.core.errors import AppError, Conflict, NotFound, require
from app.modules.auth.models import User
from app.modules.fleet import service as fleet
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.instructors.service import LOCAL, is_available, on_shift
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
        Instructor.is_active, Instructor.deleted_at.is_(None))
        .order_by(Instructor.id).with_for_update()).all()
    vehicles = db.execute(text("SELECT id, vehicle_type, status FROM vehicles WHERE deleted_at IS NULL")).all()
    absent = db.scalars(select(InstructorAbsence).where(
        InstructorAbsence.starts_at < end, InstructorAbsence.ends_at > start)).all()
    busy = db.scalars(select(Lesson).where(
        Lesson.status.in_(["scheduled", "completed"]), Lesson.id != exclude,
        Lesson.starts_at < end, Lesson.ends_at > start)).all()
    return instructors, vehicles, absent, busy


def overlaps(row, start, end):
    return utc(row.starts_at) < end and utc(row.ends_at) > start


def allocate(db, enr, starts_at, *, instructor_id=None, vehicle_id=None,
             preferred_instructor_ids=(), preferred_vehicle_id=None, exclude_lesson_id=None,
             duration_minutes=None, preview=False):
    """Return one eligible resource pair, or all available IDs for a schedule preview."""
    start = utc(starts_at)
    duration = duration_minutes or enr.lesson_minutes
    end = start + MINUTE * duration
    require(start > datetime.now(UTC) and on_shift("both", start, end)
            and not (start.minute % 15 or start.second or start.microsecond),
            "OUTSIDE_HOURS", "Choose a future 15-minute slot between 06:00 and 20:00")

    if instructor_id is not None:
        db.scalar(select(Instructor).where(Instructor.id == instructor_id).with_for_update())
    if vehicle_id is not None:
        try:
            vehicle = fleet.get_vehicle(db, vehicle_id, lock=True)
        except NotFound:
            raise Conflict("VEHICLE_UNAVAILABLE", "Vehicle unavailable") from None
        require(vehicle.status == "active", "VEHICLE_UNAVAILABLE", "Vehicle unavailable", 409)
        require(vehicle.vehicle_type == enr.vehicle_type, "VEHICLE_TYPE_MISMATCH", "Wrong vehicle type")

    instructors, vehicles, absences, busy = resources(db, start, end, exclude_lesson_id)
    clashes = [row for row in busy if overlaps(row, start, end)]
    learner_busy = any(row.learner_id == enr.learner_id for row in clashes)
    if learner_busy:
        if preview:
            return {"starts_at": start.astimezone(LOCAL), "instructor_ids": [], "vehicle_ids": []}
        raise Conflict("LEARNER_BUSY", "Learner busy")

    blocked = {row.instructor_id for row in clashes}
    blocked.update(row.instructor_id for row in absences if overlaps(row, start, end))
    qualified = [teacher for teacher in instructors
                 if getattr(teacher, "can_teach_" + enr.vehicle_type)]
    if instructor_id is not None:
        selected = next((teacher for teacher in qualified if teacher.id == instructor_id), None)
        require(selected, "INVALID_INSTRUCTOR", "Instructor unavailable or unqualified")
        require(is_available(selected, start, end), "OUTSIDE_SHIFT", "Outside instructor availability")
        require(instructor_id not in blocked, "INSTRUCTOR_BUSY", "Instructor busy", 409)
        teachers = [selected]
    else:
        teachers = [teacher for teacher in qualified if teacher.id not in blocked
                    and is_available(teacher, start, end)]
        preferred = {teacher_id: index for index, teacher_id in enumerate(preferred_instructor_ids)}
        teachers.sort(key=lambda teacher: (
            preferred.get(teacher.id, len(preferred)),
            bool(getattr(enr, "prefers_female_instructor", False)) and teacher.gender != "female",
            teacher.id,
        ))

    taken = {row.vehicle_id for row in clashes}
    cars = [vehicle.id for vehicle in vehicles if vehicle.status == "active"
            and vehicle.vehicle_type == enr.vehicle_type and vehicle.id not in taken]
    cars.sort(key=lambda item: (item != preferred_vehicle_id, item))
    if vehicle_id is not None:
        require(vehicle_id in cars, "VEHICLE_BUSY", "Vehicle busy", 409)
        cars = [vehicle_id]

    if preview:
        return {"starts_at": start.astimezone(LOCAL),
                "instructor_ids": [teacher.id for teacher in teachers], "vehicle_ids": cars}
    require(teachers and cars, "NO_RESOURCE_AVAILABLE", "No eligible instructor and vehicle are available", 409)
    return {"starts_at": start, "ends_at": end,
            "instructor_id": teachers[0].id, "vehicle_id": cars[0]}


def get_availability(db, actor, eid, day):
    enr = enrollment(db, actor, eid)
    start = datetime(day.year, day.month, day.day, 6, tzinfo=LOCAL)
    close = start.replace(hour=20)
    slots = []
    while start + MINUTE * enr.lesson_minutes <= close:
        if start > datetime.now(UTC):
            option = allocate(db, enr, start, preview=True)
            if option["instructor_ids"] and option["vehicle_ids"]:
                slots.append(option)
        start += 15 * MINUTE
    return slots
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
    require(actor.role in ("staff", "learner"),
            "FORBIDDEN", "Only staff or the learner can book a lesson", 403)
    enr = enrollment(db, actor, req.enrollment_id, lock=True)
    existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == idempotency_key))
    if existing:
        same_request = (
            existing.created_by == actor.id
            and existing.enrollment_id == enr.id
            and utc(existing.starts_at) == utc(req.starts_at)
            and (req.instructor_id is None or existing.instructor_id == req.instructor_id)
            and (req.vehicle_id is None or existing.vehicle_id == req.vehicle_id)
        )
        if same_request:
            return existing
        raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used")
    allocation = allocate(
        db, enr, req.starts_at, instructor_id=req.instructor_id, vehicle_id=req.vehicle_id,
        preferred_instructor_ids=req.preferred_instructor_ids,
    )
    start, end = allocation["starts_at"], allocation["ends_at"]
    kind = lesson_type or ("refresher" if enr.is_per_lesson else
                           "course" if balance(db, enr)["remaining"] else "extra")
    row = Lesson(enrollment_id=enr.id, learner_id=enr.learner_id,
                 instructor_id=allocation["instructor_id"], vehicle_id=allocation["vehicle_id"],
                 starts_at=start, ends_at=end, lesson_type=kind,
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
            require(existing.status == "scheduled", "INVALID_TRANSITION",
                    "This trial attempt is already closed; use a new idempotency key", 409)
            return existing
        raise Conflict("IDEMPOTENCY_CONFLICT", "Key already used")
    context = SimpleNamespace(learner_id=learner.id, vehicle_type=course.vehicle_type,
                              lesson_minutes=min(course.lesson_minutes, 30),
                              prefers_female_instructor=learner.prefers_female_instructor)
    allocation = allocate(db, context, starts_at)
    start, end = allocation["starts_at"], allocation["ends_at"]
    row = Lesson(learner_id=learner.id, enrollment_id=None,
                 instructor_id=allocation["instructor_id"], vehicle_id=allocation["vehicle_id"],
                 starts_at=start, ends_at=end, lesson_type="trial",
                 created_by=actor.id, idempotency_key=idempotency_key,
                 is_pickup=bool(pickup_address), pickup_address=pickup_address)
    db.add(row)
    db.flush()
    return row


def view(row, db=None):
    result = {**{field: getattr(row, field) for field in (
        "id", "enrollment_id", "learner_id", "instructor_id", "vehicle_id",
        "lesson_type", "status", "version", "needs_attention")},
        "starts_at": utc(row.starts_at), "ends_at": utc(row.ends_at)}
    if db is not None:
        result["instructor_label"] = db.scalar(select(User.full_name).join(Instructor).where(
            Instructor.id == row.instructor_id))
        result["vehicle_label"] = db.scalar(text(
            "SELECT display_name FROM vehicles WHERE id=:id"), {"id": row.vehicle_id})
    return result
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
        if not enquiry:
            raise NotFound()
        trial_key = f"trial-enquiry-{enquiry.id}"
        lesson_key = row.idempotency_key or ""
        if not (lesson_key == trial_key or lesson_key.startswith(trial_key + "-")):
            raise NotFound()
        if actor.role == "learner":
            from app.modules.learners.models import Learner
            require(db.scalar(select(Learner.id).where(
                Learner.id == row.learner_id, Learner.user_id == actor.id,
                Learner.deleted_at.is_(None))), "NOT_FOUND", "Lesson not found", 404)
        require(enquiry.status == "trial_scheduled",
                "INVALID_TRANSITION", "Trial is no longer active", 409)
        enr = db.get(Course, enquiry.course_id)
        if not enr:
            raise NotFound("Trial course missing")
    else:
        enr = enrollment(db, actor, row.enrollment_id, lock=True)
    require(row.status == "scheduled", "INVALID_TRANSITION", "Lesson already closed", 409)
    return row, enr, enquiry


def cancel_lesson(db, actor, lid, reason, now=None):
    require(actor.role in ("staff", "learner"),
            "FORBIDDEN", "Only staff or the learner can cancel a lesson", 403)
    row, enr, enquiry = scheduled(db, actor, lid, allow_trial=True)
    now = now or datetime.now(UTC)
    require(utc(row.starts_at) > now, "INVALID_TRANSITION", "Lesson already started", 409)
    late = utc(row.starts_at) - now < timedelta(hours=3)
    row.status = "late_cancelled" if late else "cancelled"
    row.cancelled_at, row.cancel_reason = now, reason
    row.version += 1
    if enquiry is not None:
        enquiry.status = "contacted"
    if not late and row.lesson_type in ("extra", "refresher"):
        billing("void_lesson_charge", db, enr, row)
    return row


def reschedule_lesson(db, actor, lid, req):
    require(actor.role in ("staff", "learner"),
            "FORBIDDEN", "Only staff or the learner can reschedule a lesson", 403)
    row, enr, _ = scheduled(db, actor, lid)
    require(row.version == req.version, "STALE_VERSION", "Refresh before moving", 409)
    require(utc(row.starts_at) - datetime.now(UTC) >= timedelta(hours=3),
            "INVALID_TRANSITION", "Too late to move this lesson", 409)
    allocation = allocate(
        db, enr, req.starts_at, instructor_id=req.instructor_id, vehicle_id=req.vehicle_id,
        preferred_instructor_ids=req.preferred_instructor_ids, exclude_lesson_id=row.id,
    )
    row.starts_at, row.ends_at = allocation["starts_at"], allocation["ends_at"]
    row.vehicle_id, row.instructor_id = allocation["vehicle_id"], allocation["instructor_id"]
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
    return [view(row, db) for row in db.scalars(query.order_by(Lesson.starts_at))]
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
        require(enquiry.status == "trial_scheduled", "INVALID_TRANSITION",
                "Trial outcome has already been recorded", 409)
        if body:
            enquiry.status = "trial_done"
        else:
            enquiry.status = "contacted"
    row.status = "completed" if body else "no_show"
    row.version += 1
    if inspect(db.connection()).has_table("notifications"):
        from app.modules.notifications.service import notify_learner
        notify_learner(db, row.learner_id, f"lesson-outcome-{row.id}",
                       "lesson_completed" if body else "lesson_no_show", row.id)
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
def add_absence(db, actor, instructor_id, start, end, reason=None):
    require(actor.role == "staff", "FORBIDDEN", "Staff access required", 403)
    start, end = utc(start), utc(end)
    require(end > start, "VALIDATION_ERROR", "End must follow start")
    teacher = db.scalar(select(Instructor).where(Instructor.id == instructor_id).with_for_update())
    if not teacher:
        raise NotFound()
    db.add(InstructorAbsence(instructor_id=instructor_id, starts_at=start, ends_at=end, reason=reason))
    db.flush()
    return reassign(db, "instructor", instructor_id, start, end)


def reassign(db, resource_type, resource_id, start, end=None, event_id=None):
    """Lock impacted future lessons and move them to currently eligible resources."""
    from types import SimpleNamespace
    from app.modules.fleet.models import Vehicle

    start = utc(start)
    end = utc(end) if end is not None else None
    now = datetime.now(UTC)
    query = select(Lesson).where(Lesson.status == "scheduled", Lesson.starts_at > now)
    if resource_type == "instructor":
        query = query.where(Lesson.instructor_id == resource_id)
    elif resource_type == "vehicle":
        query = query.where(Lesson.vehicle_id == resource_id)
    else:
        raise ValueError("resource_type must be instructor or vehicle")
    query = query.where(Lesson.starts_at < (end or datetime.max.replace(tzinfo=UTC)),
                        Lesson.ends_at > start).order_by(Lesson.starts_at, Lesson.id).with_for_update()
    affected = db.scalars(query).all()
    moved, unresolved = [], []
    for row in affected:
        learner = db.execute(text("SELECT prefers_female_instructor FROM learners WHERE id=:id"),
                             {"id": row.learner_id}).first()
        vehicle = db.get(Vehicle, row.vehicle_id)
        row.needs_attention = True
        if learner and vehicle:
            context = SimpleNamespace(learner_id=row.learner_id,
                                      vehicle_type=vehicle.vehicle_type,
                                      prefers_female_instructor=learner.prefers_female_instructor)
            duration = int((utc(row.ends_at) - utc(row.starts_at)).total_seconds() / 60)
            try:
                allocation = allocate(db, context, row.starts_at,
                                      preferred_instructor_ids=[row.instructor_id],
                                      exclude_lesson_id=row.id, duration_minutes=duration)
                row.instructor_id = allocation["instructor_id"]
                row.vehicle_id = allocation["vehicle_id"]
                row.needs_attention = False
            except AppError:
                pass
        row.version += 1
        db.flush()
        if row.needs_attention:
            unresolved.append(row.id)
        else:
            moved.append(row.id)
        if inspect(db.connection()).has_table("notifications"):
            from app.modules.notifications.service import notify_learner
            key = f"{event_id or resource_type + '-' + str(resource_id)}-{row.id}"
            notify_learner(db, row.learner_id, key,
                           "lesson_reassigned" if not row.needs_attention else "needs_attention", row.id)
    return {"reassigned": moved, "needs_attention": unresolved}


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
