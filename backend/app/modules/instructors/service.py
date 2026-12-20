from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.errors import AppError, require
from sqlalchemy import select

LOCAL = ZoneInfo(settings.timezone)
SHIFTS = {"morning": (6, 13), "evening": (13, 20), "both": (6, 20)}


def on_shift(shift, start, end):
    start, end = start.astimezone(LOCAL), end.astimezone(LOCAL)
    lo, hi = SHIFTS[shift]
    midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.replace(hour=lo) <= start < end <= midnight.replace(hour=hi)


def _time(value):
    return time.fromisoformat(value) if isinstance(value, str) else value


def _inside(ranges, start, end):
    return any(_time(item["start"]) <= start and end <= _time(item["end"]) for item in ranges)


def is_available(instructor, start, end, *, weekly=None, overrides=None):
    """Check a whole lesson against local weekly rules, exceptions and legacy shift fallback."""
    local_start, local_end = start.astimezone(LOCAL), end.astimezone(LOCAL)
    if local_start.date() != local_end.date():
        return False
    weekly = instructor.weekly_availability if weekly is None else weekly
    overrides = instructor.availability_overrides if overrides is None else overrides
    date_key = local_start.date().isoformat()
    override = next((item for item in overrides if item["date"] == date_key), None)
    if override is not None:
        if override.get("closed", False):
            return False
        windows, breaks = override.get("windows", []), override.get("breaks", [])
    else:
        weekday = next((item for item in weekly if item["weekday"] == local_start.weekday()), None)
        if weekday is None:
            return on_shift(instructor.shift, start, end)
        windows, breaks = weekday.get("windows", []), weekday.get("breaks", [])

    start_time, end_time = local_start.time().replace(tzinfo=None), local_end.time().replace(tzinfo=None)
    if not _inside(windows, start_time, end_time):
        return False
    return not any(_time(item["start"]) < end_time and _time(item["end"]) > start_time
                   for item in breaks)


def _validate_ranges(windows, breaks):
    def validate_nonoverlap(items, label):
        ordered = sorted(items, key=lambda item: _time(item["start"]))
        for item in ordered:
            start, end = _time(item["start"]), _time(item["end"])
            require(time(6) <= start < end <= time(20), "VALIDATION_ERROR",
                    f"{label} must fit within school hours")
        for previous, current in zip(ordered, ordered[1:]):
            require(_time(current["start"]) >= _time(previous["end"]), "VALIDATION_ERROR",
                    f"{label} cannot overlap")

    validate_nonoverlap(windows, "Availability windows")
    validate_nonoverlap(breaks, "Breaks")
    for pause in breaks:
        require(any(_time(window["start"]) <= _time(pause["start"])
                    and _time(pause["end"]) <= _time(window["end"]) for window in windows),
                "VALIDATION_ERROR", "Each break must fit inside an availability window")


def validate_availability(weekly, overrides):
    weekdays = [item["weekday"] for item in weekly]
    dates = [item["date"] for item in overrides]
    require(len(weekdays) == len(set(weekdays)), "VALIDATION_ERROR", "Each weekday can appear once")
    require(len(dates) == len(set(dates)), "VALIDATION_ERROR", "Each override date can appear once")
    for item in weekly:
        _validate_ranges(item.get("windows", []), item.get("breaks", []))
    for item in overrides:
        if item.get("closed", False):
            require(not item.get("windows") and not item.get("breaks"),
                    "VALIDATION_ERROR", "A closed date cannot include working windows or breaks")
        else:
            require(item.get("windows"), "VALIDATION_ERROR", "An open date override needs a working window")
            _validate_ranges(item.get("windows", []), item.get("breaks", []))


def get_windows(db, actor):
    from .models import Instructor

    instructor = db.scalar(select(Instructor).where(
        Instructor.user_id == actor.id, Instructor.is_active, Instructor.deleted_at.is_(None)))
    require(instructor, "NOT_FOUND", "Instructor profile not found", 404)
    return {"version": instructor.availability_version,
            "weekly": instructor.weekly_availability,
            "overrides": instructor.availability_overrides}


def _active_instructor(db, user_id, *, lock=False):
    from .models import Instructor

    query = select(Instructor).where(
        Instructor.user_id == user_id, Instructor.is_active, Instructor.deleted_at.is_(None))
    if lock:
        query = query.with_for_update()
    instructor = db.scalar(query)
    require(instructor, "NOT_FOUND", "Instructor profile not found", 404)
    return instructor


def attendance_for_day(db, instructor_id, attendance_date):
    from .models import InstructorAttendance

    record = db.scalar(select(InstructorAttendance).where(
        InstructorAttendance.instructor_id == instructor_id,
        InstructorAttendance.attendance_date == attendance_date))
    return {"date": attendance_date, "status": record.status if record else None,
            "recorded_at": record.recorded_at if record else None}


def get_my_attendance(db, actor, attendance_date):
    instructor = _active_instructor(db, actor.id)
    return attendance_for_day(db, instructor.id, attendance_date)


def attendance_history(db, actor, start_date, end_date):
    from .models import InstructorAttendance

    instructor = _active_instructor(db, actor.id)
    records = db.scalars(select(InstructorAttendance).where(
        InstructorAttendance.instructor_id == instructor.id,
        InstructorAttendance.attendance_date >= start_date,
        InstructorAttendance.attendance_date <= end_date,
    ).order_by(InstructorAttendance.attendance_date)).all()
    return [{"date": row.attendance_date, "status": row.status,
             "recorded_at": row.recorded_at} for row in records]


def record_my_attendance(db, actor, attendance_date, status):
    from .models import InstructorAttendance

    instructor = _active_instructor(db, actor.id, lock=True)
    record = db.scalar(select(InstructorAttendance).where(
        InstructorAttendance.instructor_id == instructor.id,
        InstructorAttendance.attendance_date == attendance_date).with_for_update())
    if record is None:
        record = InstructorAttendance(instructor_id=instructor.id,
                                      attendance_date=attendance_date, status=status)
        db.add(record)
    else:
        record.status = status
        record.recorded_at = datetime.now(timezone.utc)
    db.flush()
    return {"date": attendance_date, "status": record.status,
            "recorded_at": record.recorded_at}


def attendance_roster(db, attendance_date):
    from app.modules.auth.models import User
    from .models import Instructor, InstructorAttendance

    query = select(Instructor.id.label("instructor_id"), User.full_name,
                   InstructorAttendance.status, InstructorAttendance.recorded_at).join(
        User, User.id == Instructor.user_id).outerjoin(
        InstructorAttendance,
        (InstructorAttendance.instructor_id == Instructor.id)
        & (InstructorAttendance.attendance_date == attendance_date)
    ).where(Instructor.is_active, Instructor.deleted_at.is_(None),
            User.is_active, User.deleted_at.is_(None), User.role == "instructor")
    return db.execute(query.order_by(User.full_name, Instructor.id)).mappings().all()


def set_windows(db, actor, weekly, overrides, version):
    from app.modules.scheduling.models import Lesson
    from .models import Instructor

    instructor = db.scalar(select(Instructor).where(
        Instructor.user_id == actor.id, Instructor.is_active, Instructor.deleted_at.is_(None)
    ).with_for_update())
    require(instructor, "NOT_FOUND", "Instructor profile not found", 404)
    require(version == instructor.availability_version, "STALE_VERSION",
            "Availability changed; refresh before saving", 409)
    validate_availability(weekly, overrides)

    now = datetime.now(timezone.utc)
    reservations = db.scalars(select(Lesson).where(
        Lesson.instructor_id == instructor.id, Lesson.status == "scheduled",
        Lesson.starts_at >= now).with_for_update()).all()
    for lesson in reservations:
        if not is_available(instructor, lesson.starts_at, lesson.ends_at,
                            weekly=weekly, overrides=overrides):
            raise AppError(409, "BOOKING_CONFLICT",
                           "Availability changes cannot exclude an already-booked lesson")

    instructor.weekly_availability = weekly
    instructor.availability_overrides = overrides
    instructor.availability_version += 1
    db.commit()
    db.refresh(instructor)
    return {"version": instructor.availability_version,
            "weekly": instructor.weekly_availability,
            "overrides": instructor.availability_overrides}
