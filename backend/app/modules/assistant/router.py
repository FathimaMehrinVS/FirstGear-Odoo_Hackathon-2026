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
    choices = {"cancel": "Cancellation rules", "unread": "Unread notifications"}
    if role == "learner":
        choices.update(today="My classes today", upcoming="My upcoming classes",
                       next="My next class", left="Lessons left to book", weak="Weakest skill",
                       fees="My outstanding fees", licence="My licence status")
    elif role == "instructor":
        choices.update(today="My assigned classes today", next="My next lesson")
    if role in ("owner", "staff"):
        choices.update(today="Today’s school schedule", next="Next school lesson",
                       attention="Lessons needing attention", dues="School outstanding dues",
                       leads="Enquiries this month", trials="Trials this week")
    return choices


def local_topic(message, allowed):
    terms = {"cancel": ("cancel",), "today": ("today",), "next": ("next",),
             "left": ("left", "remaining", "credits"), "weak": ("weak", "skill", "practice"),
             "attention": ("attention", "substitute"), "unread": ("notification", "unread"),
             "fees": ("fee", "due", "owe"), "licence": ("licence", "license"),
             "dues": ("dues", "outstanding"), "leads": ("enquir", "lead"), "trials": ("trial",),
             "upcoming": ("upcoming", "classes", "lessons", "lesson")}
    normalized = message.casefold()
    topic = next((key for key, words in terms.items() if key in allowed and
                  any(word in normalized for word in words)), None)
    if topic is None and "next" in allowed and "upcoming" in normalized:
        return "next"
    return topic or "unknown"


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
        database_sources = {"Schedule", "Inbox", "Front office", "Billing", "Licensing", "Enrollments", "Progress"}
        response_mode = "Rules"
        if source in database_sources:
            generated = provider.grounded_answer(body.message, actor.role, topic, answer) if mode == "Groq" else None
            if generated:
                answer = generated
                response_mode = "Groq + database context"
            else:
                response_mode = "Database fallback"
        return dict(answer=answer, source=source, mode=response_mode,
                    suggestions=list(allowed.values()), actions=[])

    def scheduled_answer(rows, heading, empty):
        now = datetime.now(service.UTC)
        upcoming = [row for row in rows if row["status"] == "scheduled" and service.utc(row["starts_at"]) > now]
        if not upcoming:
            return reply(empty, "Schedule")
        lines = []
        for row in upcoming[:5]:
            when = service.utc(row["starts_at"]).astimezone(service.LOCAL)
            lesson = "Trial lesson" if row["lesson_type"] == "trial" else "Driving lesson"
            lines.append(f"{when:%a %d %b at %H:%M} · {lesson}")
        return reply(heading + ": " + "; ".join(lines), "Schedule")

    if topic not in allowed:
        return reply("I can only answer questions in your workspace. Try a suggestion below.", "Help")
    if topic == "today":
        today = datetime.now(service.LOCAL).date()
        rows = service.lessons(db, actor, today)
        if actor.role in ("learner", "instructor"):
            subject = "Your remaining classes today" if actor.role == "learner" else "Your assigned lessons today"
            return scheduled_answer(rows, subject, "You have no more lessons scheduled today.")
        count = sum(row["status"] == "scheduled" for row in rows)
        return reply(f"Today’s schedule has {count} scheduled lessons and {len(rows)} total entries.", "Schedule")
    if topic == "upcoming" and actor.role == "learner":
        return scheduled_answer(service.lessons(db, actor), "Your upcoming classes",
                                "You have no upcoming lessons booked.")
    if topic == "next":
        now = datetime.now(service.UTC)
        for row in service.lessons(db, actor):
            if row["status"] == "scheduled" and service.utc(row["starts_at"]) > now:
                when = service.utc(row["starts_at"]).astimezone(service.LOCAL)
                subject = "Your next class" if actor.role == "learner" else "Your next lesson" if actor.role == "instructor" else "The next school lesson"
                return reply(f"{subject} starts {when:%d %b %Y at %H:%M %Z}.", "Schedule")
        return reply("No upcoming lessons.", "Schedule") if actor.role in ("learner", "instructor") else reply("There are no upcoming school lessons.", "Schedule")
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
