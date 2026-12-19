from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload
from zoneinfo import ZoneInfo

from app.core.errors import AppError
from app.modules.billing.models import Invoice
from app.modules.crm.models import Enquiry
from app.modules.enrollment.models import Enrollment
from app.modules.learners.models import Learner


def _error(status: int, code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status, code, message, details)


def search_learners(db: Session, search: str | None = None, status: str | None = None, offset: int = 0, limit: int = 50, actor=None) -> dict:
    statement = select(Learner).where(Learner.deleted_at.is_(None))
    if status:
        statement = statement.where(Learner.status == status)
    if actor is not None and getattr(actor, "role", None) == "instructor":
        instructor_id = getattr(actor, "instructor_id", None)
        if instructor_id is None:
            return {"items": [], "total": 0}
        try:
            from app.modules.scheduling.models import Lesson
            statement = statement.where(Learner.id.in_(select(Lesson.learner_id).where(Lesson.instructor_id == instructor_id)))
        except ImportError:
            return {"items": [], "total": 0}
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Learner.full_name.ilike(term), Learner.phone.ilike(term)))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    items = list(db.scalars(statement.order_by(Learner.full_name).offset(offset).limit(limit)).all())
    return {"items": items, "total": total}


def get_learner(db: Session, learner_id: int, actor=None) -> Learner:
    learner = db.scalar(select(Learner).where(Learner.id == learner_id, Learner.deleted_at.is_(None)))
    if learner is None:
        raise _error(404, "NOT_FOUND", "Learner was not found.")
    role = getattr(actor, "role", None) if actor is not None else None
    if role == "learner" and getattr(actor, "learner_id", None) != learner_id:
        raise _error(404, "NOT_FOUND", "Learner was not found.")
    if role == "instructor":
        instructor_id = getattr(actor, "instructor_id", None)
        try:
            from app.modules.scheduling.models import Lesson
            assigned = db.scalar(select(Lesson.id).where(Lesson.instructor_id == instructor_id, Lesson.learner_id == learner_id).limit(1)) if instructor_id else None
        except ImportError:
            assigned = None
        if assigned is None:
            raise _error(404, "NOT_FOUND", "Learner was not found.")
    return learner


def update_learner(db: Session, learner_id: int, changes: dict) -> Learner:
    learner = get_learner(db, learner_id)
    for key, value in changes.items():
        if key not in {"full_name", "phone", "email", "date_of_birth", "gender", "address", "pickup_address", "guardian_name", "guardian_phone", "prefers_female_instructor"}:
            continue
        setattr(learner, key, value)
    db.commit()
    db.refresh(learner)
    return learner


def get_learner_history(db: Session, learner_id: int, actor=None) -> dict:
    learner = get_learner(db, learner_id, actor)
    items: list[dict] = [{"kind": "learner", "title": "Learner profile created", "detail": None, "occurred_at": learner.created_at}]
    enquiries = db.scalars(select(Enquiry).where(Enquiry.learner_id == learner_id).order_by(Enquiry.created_at)).all()
    for enquiry in enquiries:
        items.append({"kind": "enquiry", "title": f"Enquiry {enquiry.status.replace('_', ' ')}", "detail": enquiry.notes, "occurred_at": enquiry.updated_at})
    invoices = db.scalars(select(Invoice).options(selectinload(Invoice.payments)).where(Invoice.learner_id == learner_id).order_by(Invoice.issue_date)).all()
    for invoice in invoices:
        items.append({"kind": "invoice", "title": f"Invoice {invoice.invoice_no}", "detail": f"Total {invoice.total_amount:.2f}", "occurred_at": invoice.created_at})
        for payment in invoice.payments:
            items.append({"kind": "payment", "title": "Payment recorded", "detail": f"{payment.amount:.2f} by {payment.method}", "occurred_at": payment.paid_at})
    try:
        from app.modules.scheduling.models import Lesson
        lessons = db.scalars(select(Lesson).where(Lesson.learner_id == learner_id).order_by(Lesson.starts_at.desc())).all()
        for lesson in lessons:
            if lesson.lesson_type == "trial":
                title = f"Trial lesson {lesson.status.replace('_', ' ')}"
            else:
                title = f"{lesson.lesson_type.replace('_', ' ').title()} lesson {lesson.status.replace('_', ' ')}"
            items.append({
                "kind": "lesson", "title": title,
                "detail": lesson.instructor_remarks,
                "occurred_at": lesson.starts_at,
            })
    except ImportError:
        pass
    items.sort(key=lambda item: item["occurred_at"], reverse=True)
    return {"learner_id": learner_id, "items": items}


def get_parent_view(db: Session, token: str) -> dict:
    learner = db.scalar(select(Learner).options(selectinload(Learner.enrollments).selectinload(Enrollment.course)).where(Learner.parent_access_token == token, Learner.deleted_at.is_(None)))
    if learner is None:
        raise _error(404, "NOT_FOUND", "This parent link is invalid or has expired.")
    due = db.scalar(select(func.coalesce(func.sum(Invoice.total_amount - Invoice.amount_paid), 0)).where(Invoice.learner_id == learner.id, Invoice.status != "void")) or 0
    invoices = db.scalars(select(Invoice).where(Invoice.learner_id == learner.id).order_by(Invoice.issue_date.desc(), Invoice.id.desc())).all()
    course = learner.enrollments[-1].course.name if learner.enrollments else None
    balance = {"total": sum((enrollment.lessons_total or 0) for enrollment in learner.enrollments), "consumed": 0, "booked": 0, "remaining": 0}
    for enrollment in learner.enrollments:
        try:
            from app.modules.enrollment.service import get_lesson_balance
            item = get_lesson_balance(db, enrollment.id)
            balance["consumed"] += item.consumed
            balance["booked"] += item.booked
        except (ImportError, AttributeError):
            pass
    balance["remaining"] = max(0, balance["total"] - balance["consumed"] - balance["booked"])
    licence = None
    try:
        from app.modules.licensing.service import get_licence_summary
        licence = get_licence_summary(db, learner.id)
    except (ImportError, AttributeError):
        pass
    progress = []
    next_lesson = None
    try:
        from app.modules.scheduling.models import Lesson, LessonSkillRating, Skill
        next_lesson = db.scalar(
            select(Lesson.starts_at).where(
                Lesson.learner_id == learner.id, Lesson.status == "scheduled",
                Lesson.starts_at > func.now(),
            ).order_by(Lesson.starts_at).limit(1)
        )
        progress = [
            {"skill": skill_name, "rating": rating,
             "lesson_date": (starts_at.astimezone(ZoneInfo("Asia/Kolkata")) if starts_at.tzinfo else starts_at).date(),
             "remarks": remarks}
            for skill_name, rating, starts_at, remarks in db.execute(
                select(Skill.name, LessonSkillRating.rating, Lesson.starts_at, Lesson.instructor_remarks)
                .join(LessonSkillRating, LessonSkillRating.skill_id == Skill.id)
                .join(Lesson, Lesson.id == LessonSkillRating.lesson_id)
                .where(Lesson.learner_id == learner.id, Lesson.status == "completed")
                .order_by(Lesson.starts_at.desc(), Skill.sort_order)
                .limit(8)
            )
        ]
    except ImportError:
        pass
    return {"learner": {"full_name": learner.full_name, "course": course, "next_lesson": next_lesson}, "balance": balance, "progress": progress, "licence": licence, "due": str(due), "invoices": invoices}


def get_parent_link(db: Session, learner_id: int) -> dict:
    import secrets
    learner = get_learner(db, learner_id)
    if learner.parent_access_token is None:
        learner.parent_access_token = secrets.token_urlsafe(32)
        db.commit()
        db.refresh(learner)
    return {"learner_id": learner.id, "token": learner.parent_access_token, "path": f"/p/{learner.parent_access_token}"}
