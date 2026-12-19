from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.modules.learners import service
from app.modules.learners.schemas import LearnerHistoryOut, LearnerOut, LearnerPage, LearnerUpdate, ParentLinkOut, ParentViewOut

router = APIRouter(tags=["learners", "parent view"])


@router.get("/v1/learners", response_model=LearnerPage)
def get_learners(search: str | None = None, status_filter: str | None = Query(default=None, alias="status"), offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff", "instructor"))):
    return service.search_learners(db, search, status_filter, offset, limit, _actor)


@router.get("/v1/learners/{learner_id}", response_model=LearnerOut)
def get_learner(learner_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    return service.get_learner(db, learner_id, actor)


@router.patch("/v1/learners/{learner_id}", response_model=LearnerOut)
def patch_learner(learner_id: int, body: LearnerUpdate, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.update_learner(db, learner_id, body.model_dump(exclude_unset=True))


@router.get("/v1/learners/{learner_id}/history", response_model=LearnerHistoryOut)
def get_history(learner_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor"))):
    return service.get_learner_history(db, learner_id, actor)


@router.post("/v1/learners/{learner_id}/parent-link", response_model=ParentLinkOut)
def post_parent_link(learner_id: int, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.get_parent_link(db, learner_id)


@router.get("/v1/parent/{token}", response_model=ParentViewOut)
def get_parent(token: str, db: Session = Depends(get_db)):
    return service.get_parent_view(db, token)
