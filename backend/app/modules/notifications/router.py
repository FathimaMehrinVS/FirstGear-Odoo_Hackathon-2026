from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import NotFound
from .models import Notification

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def inbox(actor=Depends(get_current_user), db=Depends(get_db), limit: int = Query(50, ge=1, le=100),
          offset: int = Query(0, ge=0)):
    return db.execute(select(Notification.id, Notification.kind, Notification.message,
        Notification.is_read, Notification.created_at).where(Notification.user_id == actor.id,
        Notification.channel == "in_app").order_by(Notification.id.desc()).limit(limit).offset(offset)).mappings().all()


@router.patch("/{nid}/read")
def mark_read(nid: int, actor=Depends(get_current_user), db=Depends(get_db)):
    row = db.scalar(select(Notification).where(Notification.id == nid,
        Notification.user_id == actor.id, Notification.channel == "in_app"))
    if not row:
        raise NotFound()
    row.is_read = True
    db.commit()
    return {"id": nid, "is_read": True}
