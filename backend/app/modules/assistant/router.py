from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from app.core.db import get_db
from app.core.deps import require_roles
from . import provider
from app.modules.scheduling import service
from app.modules.scheduling.models import Lesson

router = APIRouter(prefix="/assistant", tags=["Assistant"])
access = Depends(require_roles("owner", "staff", "instructor", "learner"))


class Question(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@router.get("/status")
def status(actor=access):
    active = provider.enabled()
    return {"mode": "groq" if active else "rules", "ai_enabled": active,
            "suggestions": list(topics(actor.role).values())}


def topics(role):
    choices = {"cancel": "Cancellation rules", "today": "Today’s lessons",
               "next": "Next scheduled lesson", "unread": "Unread notifications"}
    if role == "learner":
        choices.update(left="Lessons left to book", weak="Weakest skill",
                       fees="My outstanding fees", licence="My licence status")
    if role in ("owner", "staff"):
        choices.update(attention="Lessons needing attention", dues="School outstanding dues",
                       leads="Enquiries this month", trials="Trials this week")
    return choices


def local_topic(message, allowed):
    terms = {"cancel": ("cancel",), "today": ("today",), "next": ("next", "upcoming"),
             "left": ("left", "remaining", "credits"), "weak": ("weak", "skill", "practice"),
             "attention": ("attention", "substitute"), "unread": ("notification", "unread"),
             "fees": ("fee", "due", "owe"), "licence": ("licence", "license"),
             "dues": ("dues", "outstanding"), "leads": ("enquir", "lead"), "trials": ("trial",)}
    return next((key for key, words in terms.items() if key in allowed and
                 any(word in message.casefold() for word in words)), "unknown")


@router.post("/chat")
def chat(body: Question, actor=access, db=Depends(get_db)):
    allowed = topics(actor.role)
    if actor.role == "learner" and "school" in body.message.casefold() and any(
            term in body.message.casefold() for term in ("due", "outstanding", "revenue")):
        return dict(answer="I can only show your own balance.", source="Help", mode="Local rules",
                    suggestions=list(allowed.values()), actions=[])
    topic = provider.classify(body.message, allowed)
    mode = "Groq" if topic is not None else "Local rules"
    if topic is None:
        topic = local_topic(body.message, allowed)

    def reply(answer, source="Training rules"):
        return dict(answer=answer, source=source, mode=mode, suggestions=list(allowed.values()), actions=[])

    if topic not in allowed:
        return reply("I can only answer questions in your workspace. Try a suggestion below.", "Help")
    if topic == "today":
        rows = service.lessons(db, actor, datetime.now(service.LOCAL).date())
        count = sum(row["status"] == "scheduled" for row in rows)
        return reply(f"Today’s schedule has {count} scheduled lessons and {len(rows)} total entries.", "Schedule")
    if topic == "next":
        now = datetime.now(service.UTC)
        for row in service.lessons(db, actor):
            if row["status"] == "scheduled" and service.utc(row["starts_at"]) > now:
                when = service.utc(row["starts_at"]).astimezone(service.LOCAL)
                return reply(f"The next lesson starts {when:%d %b %Y at %H:%M %Z}.", "Schedule")
        return reply("No upcoming lessons.", "Schedule")
    if topic == "unread":
        from app.modules.notifications.models import Notification
        count = db.scalar(select(func.count(Notification.id)).where(
            Notification.channel == "in_app", Notification.user_id == actor.id,
            Notification.is_read.is_(False)))
        return reply(f"You have {count} unread notifications.", "Inbox")
    if topic in ("dues", "leads", "trials") and actor.role in ("owner", "staff"):
        from app.modules.crm.service import front_office_summary
        stats = front_office_summary(db)
        answers = {"dues": f"Outstanding fees total ₹{stats['outstanding_total']:,.2f}.",
                   "leads": f"This month the office received {stats['enquiries_this_month']} enquiries.",
                   "trials": f"There are {stats['trials_this_week']} scheduled trials this week."}
        return reply(answers[topic], "Front office")
    if topic == "cancel":
        return reply("Cancelling less than three hours before the start uses a lesson.")
    if topic == "attention" and actor.role in ("staff", "owner"):
        count = db.scalar(select(func.count()).select_from(Lesson).where(
            Lesson.needs_attention, Lesson.status == "scheduled"))
        return reply(f"{count} scheduled lessons need attention.", "Schedule")
    if actor.role == "learner":
        if topic == "fees":
            from app.modules.billing.models import Invoice
            due = db.scalar(select(func.sum(Invoice.total_amount - Invoice.amount_paid)).where(
                Invoice.learner_id == actor.learner_id, Invoice.status != "void")) or 0
            return reply(f"Your outstanding balance is ₹{due:,.2f}.", "Billing")
        if topic == "licence":
            from app.modules.licensing.service import get_licence_summary
            row = get_licence_summary(db, actor.learner_id)
            return reply("Current stage: " + row["stage"].replace("_", " ") if row else
                         "No application recorded.", "Licensing")
        if topic == "left":
            ids = db.scalars(text("""SELECT e.id FROM enrollments e JOIN learners l ON l.id=e.learner_id
                JOIN courses c ON c.id=e.course_id WHERE l.user_id=:uid AND e.status='active'
                AND NOT c.is_per_lesson ORDER BY e.id"""), {"uid": actor.id}).all()
            lines = []
            for eid in ids:
                result = service.balance(db, service.enrollment(db, actor, eid))
                lines.append(f"Enrollment {eid} has {result['remaining']} lessons left to book.")
            return reply(" ".join(lines) or "No active lesson package.", "Enrollments")
        if topic == "weak":
            lid = db.scalar(text("SELECT id FROM learners WHERE user_id=:uid"), {"uid": actor.id})
            scores = service.get_progress(db, actor, lid) if lid else []
            if scores:
                skill = min(scores, key=lambda item: item["rating"])
                return reply(f"Practice {skill['name']} next. Latest score {skill['rating']}/5.", "Progress")
            return reply("No skill ratings yet.", "Progress")
    return reply("Choose one of the suggested questions.")
