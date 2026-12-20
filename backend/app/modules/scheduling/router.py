from datetime import date, datetime
from typing import Annotated
from sqlalchemy import select
from .models import Skill

from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, Field

from app.core.db import get_db
from app.core.deps import require_roles
from . import service

router = APIRouter(tags=["Training"])
booking_reader = Depends(require_roles("owner", "staff", "learner"))
booker = Depends(require_roles("staff", "learner"))


@router.get("/scheduling/enrollments")
def booking_options(actor=booking_reader, db=Depends(get_db)):
    return service.booking_options(db, actor)


@router.get("/availability")
def availability(enrollment_id: int, date: date, actor=booking_reader, db=Depends(get_db)):
    return service.get_availability(db, actor, enrollment_id, date)




class Slot(BaseModel):
    starts_at: AwareDatetime
    instructor_id: int | None = None
    vehicle_id: int | None = None
    preferred_instructor_ids: list[int] = Field(default_factory=list, max_length=10)


class Booking(Slot):
    enrollment_id: int


@router.post("/lessons")
def book(body: Booking, key: str = Header(alias="Idempotency-Key", min_length=1, max_length=64),
         actor=booker, db=Depends(get_db)):
    row = service.book_lesson(db, actor, body, key)
    db.commit()
    return service.view(row, db)
class Move(Slot):
    version: int


class Cancellation(BaseModel):
    reason: str | None = Field(None, max_length=200)


@router.get("/lessons")
def listing(date: date | None = None, instructor_id: int | None = None, vehicle_id: int | None = None,
            learner_id: int | None = None, db=Depends(get_db),
            actor=Depends(require_roles("staff", "owner", "learner", "instructor"))):
    return service.lessons(db, actor, date, instructor_id, vehicle_id, learner_id)


@router.get("/enrollments/{eid}/lesson-balance")
def countdown(eid: int, actor=booking_reader, db=Depends(get_db)):
    return service.balance(db, service.enrollment(db, actor, eid))


@router.post("/lessons/{lid}/cancel")
def cancel(lid: int, body: Cancellation, actor=booker, db=Depends(get_db)):
    row = service.cancel_lesson(db, actor, lid, body.reason)
    db.commit()
    return service.view(row, db)


@router.patch("/lessons/{lid}/reschedule")
def move(lid: int, body: Move, actor=booker, db=Depends(get_db)):
    row = service.reschedule_lesson(db, actor, lid, body)
    db.commit()
    return service.view(row, db)
teacher = Depends(require_roles("instructor"))
reader = Depends(require_roles("staff", "owner", "learner", "instructor"))


class Completion(BaseModel):
    ratings: dict[int, Annotated[int, Field(ge=1, le=5)]] = Field(min_length=1)
    remarks: str | None = Field(None, max_length=1000)


@router.get("/instructors/me/today")
def today(actor=teacher, db=Depends(get_db)):
    return service.lessons(db, actor, datetime.now(service.LOCAL).date())


@router.get("/skills")
def skills(vehicle_type: str | None = None, actor=reader, db=Depends(get_db)):
    query = select(Skill).order_by(Skill.sort_order)
    if vehicle_type:
        query = query.where(Skill.vehicle_type == vehicle_type)
    return db.scalars(query).all()


@router.post("/lessons/{lid}/complete")
def complete(lid: int, body: Completion, actor=teacher, db=Depends(get_db)):
    row = service.finish(db, actor, lid, body)
    db.commit()
    return service.view(row, db)


@router.post("/lessons/{lid}/no-show")
def no_show(lid: int, actor=teacher, db=Depends(get_db)):
    row = service.finish(db, actor, lid)
    db.commit()
    return service.view(row, db)


@router.get("/learners/{learner_id}/progress")
def progress(learner_id: int, actor=reader, db=Depends(get_db)):
    return service.get_progress(db, actor, learner_id)
class Absence(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    reason: str | None = Field(None, max_length=200)


@router.post("/instructors/{instructor_id}/absences")
def absent(instructor_id: int, body: Absence, actor=Depends(require_roles("staff")),
           db=Depends(get_db)):
    result = service.add_absence(db, actor, instructor_id, **body.model_dump())
    db.commit()
    return result
