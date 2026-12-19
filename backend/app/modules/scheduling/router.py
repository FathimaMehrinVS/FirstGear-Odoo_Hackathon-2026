from datetime import date

from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, Field

from app.core.db import get_db
from app.core.deps import require_roles
from . import service

router = APIRouter(tags=["Training"])
booker = Depends(require_roles("owner", "staff", "learner"))


@router.get("/availability")
def availability(enrollment_id: int, date: date, actor=booker, db=Depends(get_db)):
    return service.get_availability(db, actor, enrollment_id, date)




class Slot(BaseModel):
    starts_at: AwareDatetime
    instructor_id: int
    vehicle_id: int


class Booking(Slot):
    enrollment_id: int


@router.post("/lessons")
def book(body: Booking, key: str = Header(alias="Idempotency-Key", min_length=1, max_length=64),
         actor=booker, db=Depends(get_db)):
    row = service.book_lesson(db, actor, body, key)
    db.commit()
    return service.view(row)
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
def countdown(eid: int, actor=booker, db=Depends(get_db)):
    return service.balance(db, service.enrollment(db, actor, eid))


@router.post("/lessons/{lid}/cancel")
def cancel(lid: int, body: Cancellation, actor=booker, db=Depends(get_db)):
    row = service.cancel_lesson(db, actor, lid, body.reason)
    db.commit()
    return service.view(row)


@router.patch("/lessons/{lid}/reschedule")
def move(lid: int, body: Move, actor=booker, db=Depends(get_db)):
    row = service.reschedule_lesson(db, actor, lid, body)
    db.commit()
    return service.view(row)
