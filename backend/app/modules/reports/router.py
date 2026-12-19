from datetime import date, datetime, timedelta, time
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import require
from app.modules.billing.models import Invoice, Payment
from app.modules.crm.models import Course, Enquiry
from app.modules.enrollment.models import Enrollment
from app.modules.enrollment.service import get_lesson_balance
from app.modules.fleet.models import VehicleEvent
from app.modules.instructors.models import Instructor
from app.modules.licensing.models import LicenceTestAttempt
from app.modules.scheduling import service as training
from app.modules.scheduling.models import Lesson

router = APIRouter(tags=["Dashboards"])


def ratio(n, d):
    return round(100*n/d, 2) if d else None


@router.get("/reports/summary")
def summary(start: date = Query(alias="from"), end: date = Query(alias="to"),
            actor=Depends(require_roles("owner")), db=Depends(get_db)):
    require(start <= end < date.max, "INVALID_PERIOD", "Choose an ordered date range")
    low, high = [training.utc(datetime.combine(d, time.min, training.LOCAL))
                 for d in (start, end + timedelta(days=1))]
    payments = db.execute(select(Course.id, Course.name, func.sum(Payment.amount))
        .select_from(Payment).join(Invoice).outerjoin(Enrollment).outerjoin(Course)
        .where(Invoice.status != "void", Payment.paid_at >= low, Payment.paid_at < high)
        .group_by(Course.id, Course.name).order_by(Course.id)).all()
    due = db.scalar(select(func.sum(Invoice.total_amount - Invoice.amount_paid)).where(
        Invoice.status.in_(("unpaid", "partially_paid")))) or Decimal(0)
    costs = db.scalar(select(func.sum(VehicleEvent.cost)).where(
        VehicleEvent.event_date.between(start, end))) or Decimal(0)
    enquiries = dict(db.execute(select(Enquiry.status, func.count()).where(
        Enquiry.created_at >= low, Enquiry.created_at < high).group_by(Enquiry.status)).all())
    results = dict(db.execute(select(LicenceTestAttempt.result, func.count()).where(
        LicenceTestAttempt.test_date.between(start, end), LicenceTestAttempt.test_type == "dl"
    ).group_by(LicenceTestAttempt.result)).all())
    hours = training.get_lesson_stats(db, low, high)["instructor_hours"]
    rates = dict(db.execute(select(Instructor.id, Instructor.hourly_rate)
                 .where(Instructor.id.in_(hours))).all())
    compensation = {uid: (Decimal(str(h))*rates[uid]).quantize(Decimal("0.01")) for uid,h in hours.items()}
    return dict(collections=sum((p[2] for p in payments), Decimal(0)),
                by_course=[dict(id=i, name=name, amount=amount) for i,name,amount in payments],
                dues=due, hours=hours, compensation=compensation, costs=costs,
                conversion=ratio(enquiries.get("converted", 0), sum(enquiries.values())),
                pass_rate=ratio(results.get("passed", 0), results.get("passed", 0)+results.get("failed", 0)))


@router.get("/reports/operations")
def operations(actor=Depends(require_roles("owner", "staff")), db=Depends(get_db)):
    return dict(enquiries=db.scalar(select(func.count()).select_from(Enquiry)),
                active_enrollments=db.scalar(select(func.count()).select_from(Enrollment)
                                             .where(Enrollment.status == "active")),
                needs_attention=db.scalar(select(func.count()).select_from(Lesson)
                    .where(Lesson.status == "scheduled", Lesson.needs_attention)))


@router.get("/learners/me/dashboard")
def dashboard(actor=Depends(require_roles("learner")), db=Depends(get_db)):
    return dict(lessons=training.lessons(db, actor), progress=training.get_progress(db, actor, actor.learner_id),
                enrollments=[dict(**row, balance=get_lesson_balance(db, row["id"]).model_dump())
                             for row in training.booking_options(db, actor)])
