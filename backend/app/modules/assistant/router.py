from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from app.core.db import get_db
from app.core.deps import require_roles
from app.modules.scheduling import service
from app.modules.scheduling.models import Lesson

router = APIRouter(prefix="/assistant", tags=["Assistant"])
access = Depends(require_roles("owner", "staff", "instructor", "learner"))


class Question(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@router.get("/status")
def status(actor=access):
    return {"mode": "rules", "ai_enabled": False}


@router.post("/chat")
def chat(body: Question, actor=access, db=Depends(get_db)):
    query = body.message.casefold()
    suggestions = ["Cancellation rules"]
    if actor.role == "learner":
        suggestions += ["Lessons left", "Next lesson", "Weakest skill"]
    elif actor.role in ("staff", "owner"):
        suggestions.append("Needs attention")

    def reply(answer, source="Training rules"):
        return dict(answer=answer, source=source, suggestions=suggestions, actions=[])

    if "cancel" in query:
        return reply("Cancelling less than three hours before the start uses a lesson.")
    if "attention" in query and actor.role in ("staff", "owner"):
        count = db.scalar(select(func.count()).select_from(Lesson).where(
            Lesson.needs_attention, Lesson.status == "scheduled"))
        return reply(f"{count} scheduled lessons need attention.", "Schedule")
    if actor.role == "learner":
        if "left" in query or "remaining" in query:
            ids = db.scalars(text("""SELECT e.id FROM enrollments e JOIN learners l ON l.id=e.learner_id
                JOIN courses c ON c.id=e.course_id WHERE l.user_id=:uid AND e.status='active'
                AND NOT c.is_per_lesson ORDER BY e.id"""), {"uid": actor.id}).all()
            lines = []
            for eid in ids:
                result = service.balance(db, service.enrollment(db, actor, eid))
                lines.append(f"Enrollment {eid} has {result['remaining']} lessons left to book.")
            return reply(" ".join(lines) or "No active lesson package.", "Enrollments")
        if "next" in query:
            now = datetime.now(service.UTC)
            for row in service.lessons(db, actor):
                if row["status"] == "scheduled" and row["starts_at"] > now:
                    when = row["starts_at"].astimezone(service.LOCAL)
                    return reply(f"Your next lesson starts {when:%d %b %Y at %H:%M %Z}.", "Schedule")
            return reply("No upcoming lessons.", "Schedule")
        if "weak" in query:
            lid = db.scalar(text("SELECT id FROM learners WHERE user_id=:uid"), {"uid": actor.id})
            scores = service.get_progress(db, actor, lid) if lid else []
            if scores:
                skill = min(scores, key=lambda item: item["rating"])
                return reply(f"Practice {skill['name']} next. Latest score {skill['rating']}/5.", "Progress")
            return reply("No skill ratings yet.", "Progress")
    return reply("Choose one of the suggested questions.")
