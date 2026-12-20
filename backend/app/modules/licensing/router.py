from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import require
from app.modules.enrollment.service import get_enrollment
from app.modules.notifications.service import notify_learner
from app.modules.scheduling import service as slots
from app.modules.scheduling.models import Lesson
from . import service
from .models import LicenceApplication, LicenceTestAttempt

router = APIRouter(prefix="/licences", tags=["Licensing"])
office = Depends(require_roles("staff"))
reader = Depends(require_roles("learner", "staff", "owner"))


class Issue(BaseModel):
    number: str = Field(min_length=1, max_length=30)
    issued_on: date


class Booking(BaseModel):
    starts_at: AwareDatetime


class StageUpdate(BaseModel):
    stage: Literal["docs_collected", "ll_applied"]


class Outcome(BaseModel):
    result: Literal["passed", "failed"]


@router.post("/enrollments/{eid}")
def create(eid: int, actor=office, db=Depends(get_db)):
    enrollment = get_enrollment(db, eid, lock=True)
    require(enrollment.status == "active", "INVALID_TRANSITION", "Inactive enrollment", 409)
    row = service.create_application(db, enrollment)
    db.commit()
    return service.summary(row)


@router.get("")
def applications(actor=reader, db=Depends(get_db)):
    return service.list_applications(db, actor)


@router.patch("/{aid}/stage")
def update_stage(aid: int, body: StageUpdate, actor=office, db=Depends(get_db)):
    row = service.update_stage(db, aid, actor, body.stage)
    db.commit()
    db.refresh(row)
    return service.summary(row)


@router.patch("/{aid}/issue")
def issue(aid: int, body: Issue, actor=office, db=Depends(get_db)):
    row, enrollment = service.lookup(db, aid, actor)
    require(row.stage == "ll_applied" and not row.ll_issued_on,
            "INVALID_TRANSITION", "Record the learner licence application before issuing it", 409)
    require(body.number.strip() and body.issued_on <= datetime.now(slots.LOCAL).date(),
            "INVALID_ISSUE", "Provide a valid issued licence")
    row.ll_number, row.ll_issued_on = body.number.strip(), body.issued_on
    row.ll_expires_on = service.six_months(body.issued_on)
    row.stage = "ll_issued"
    db.flush()
    db.refresh(row)
    notify_learner(db, enrollment.learner_id, aid, "licence_issued", aid)
    db.commit()
    return service.summary(row)


@router.post("/{aid}/attempts")
def schedule(aid: int, body: Booking, key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64),
             actor=office, db=Depends(get_db)):
    row = service.schedule_test(db, actor, aid, body.starts_at, key)
    db.commit()
    return {"attempt_id": row.id, "vehicle_id": row.vehicle_id, "result": row.result, "lesson_id": row.lesson_id}


@router.patch("/{aid}/attempts/{tid}")
def outcome(aid: int, tid: int, body: Outcome, actor=office, db=Depends(get_db)):
    row, enrollment = service.lookup(db, aid, actor)
    attempt = db.scalar(select(LicenceTestAttempt).where(LicenceTestAttempt.id == tid,
        LicenceTestAttempt.licence_application_id == aid, LicenceTestAttempt.test_type == "dl").with_for_update())
    require(attempt, "NOT_FOUND", "Attempt unavailable", 404)
    lesson = db.get(Lesson, attempt.lesson_id, with_for_update=True)
    require(row.stage == "dl_test_booked" and attempt.result == "pending" and lesson
            and lesson.status == "scheduled" and not lesson.needs_attention
            and slots.utc(lesson.starts_at) <= datetime.now(slots.UTC),
            "INVALID_TRANSITION", "Test not ready for result", 409)
    attempt.result = body.result
    row.stage = "dl_" + body.result
    lesson.status = "completed"
    lesson.version += 1
    notify_learner(db, enrollment.learner_id, tid, row.stage, aid)
    db.commit()
    return service.summary(row)
