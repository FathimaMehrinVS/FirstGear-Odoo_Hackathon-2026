from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.modules.learners.service import get_learner
from app.modules.enrollment import service
from app.modules.enrollment.schemas import EnrollmentCreate, EnrollmentOut, EnrollmentSign, LessonBalance

router = APIRouter(tags=["enrollment"])


@router.post("/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def post_enrollment(body: EnrollmentCreate, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.enroll(db, body.learner_id, body.course_id, body.primary_instructor_id)


@router.get("/enrollments/{enrollment_id}", response_model=EnrollmentOut)
def get_enrollment(enrollment_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    enrollment = service.get_enrollment(db, enrollment_id)
    get_learner(db, enrollment.learner_id, actor)
    return enrollment


@router.get("/enrollments/{enrollment_id}/balance", response_model=LessonBalance)
def get_balance(enrollment_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    enrollment = service.get_enrollment(db, enrollment_id)
    get_learner(db, enrollment.learner_id, actor)
    return service.get_lesson_balance(db, enrollment_id)


@router.post("/enrollments/{enrollment_id}/sign", response_model=EnrollmentOut)
def post_sign(enrollment_id: int, body: EnrollmentSign, db: Session = Depends(get_db), actor=Depends(require_roles("learner", "staff"))):
    return service.sign_enrollment(db, enrollment_id, body.signed_name, actor)


@router.get("/enrollments/{enrollment_id}/credit-snapshot")
def snapshot(enrollment_id: int, actor=Depends(require_roles("owner", "staff", "learner")), db=Depends(get_db)):
    return service.credit_snapshot(db, actor, enrollment_id)
