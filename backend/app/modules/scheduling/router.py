from datetime import date

from fastapi import APIRouter, Depends

from app.core.db import get_db
from app.core.deps import require_roles
from . import service

router = APIRouter(tags=["Training"])
booker = Depends(require_roles("owner", "staff", "learner"))


@router.get("/availability")
def availability(enrollment_id: int, date: date, actor=booker, db=Depends(get_db)):
    return service.get_availability(db, actor, enrollment_id, date)
from fastapi import Header
from pydantic import AwareDatetime, BaseModel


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
