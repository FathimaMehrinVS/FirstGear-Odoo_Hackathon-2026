from fastapi import Response, APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.config import settings
from app.core.errors import NotFound
from app.core.deps import require_roles
from app.modules.learners import service
from app.modules.learners.schemas import LearnerHistoryOut, LearnerOut, LearnerRecord, LearnerPage, LearnerUpdate, ParentLinkOut, ParentViewOut

router = APIRouter(tags=["learners", "parent view"])


@router.get("/learners", response_model=LearnerPage)
def get_learners(search: str | None = None, status_filter: str | None = Query(default=None, alias="status"), offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff", "instructor"))):
    page = service.search_learners(db, search, status_filter, offset, limit, _actor)
    page["items"] = service.records(db, page["items"], _actor)
    return page


@router.get("/learners/{learner_id}", response_model=LearnerRecord)
def get_learner(learner_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    return service.records(db, [service.get_learner(db, learner_id, actor)], actor)[0]


@router.patch("/learners/{learner_id}", response_model=LearnerOut)
def patch_learner(learner_id: int, body: LearnerUpdate, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.update_learner(db, learner_id, body.model_dump(exclude_unset=True))


@router.get("/learners/{learner_id}/history", response_model=LearnerHistoryOut)
def get_history(learner_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor"))):
    return service.get_learner_history(db, learner_id, actor)


@router.get("/parent-sharing")
def sharing_status(actor=Depends(require_roles("owner", "staff"))):
    return {"enabled": settings.parent_links_enabled}


@router.post("/learners/{learner_id}/parent-link", response_model=ParentLinkOut)
def post_parent_link(learner_id: int, response: Response, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    if not settings.parent_links_enabled:
        raise NotFound()
    response.headers["Cache-Control"] = "no-store"
    return service.get_parent_link(db, learner_id)


@router.get("/parent/{token}", response_model=ParentViewOut, response_model_exclude_none=True)
def get_parent(token: str, response: Response, db: Session = Depends(get_db)):
    if not settings.parent_links_enabled:
        raise NotFound()
    response.headers["Cache-Control"] = "no-store"
    return service.get_parent_view(db, token)


@router.delete("/learners/{learner_id}/parent-link", status_code=204)
def revoke_parent(learner_id: int, db=Depends(get_db), actor=Depends(require_roles("owner", "staff"))):
    from app.modules.auth.grants import revoke
    service.get_learner(db, learner_id)
    revoke(db, f"parent:{learner_id}")
    db.commit()
