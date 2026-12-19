from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.modules.enrollment import service
from app.modules.enrollment.schemas import EnrollmentCreate, EnrollmentOut, EnrollmentSign, LessonBalance

router = APIRouter(tags=["enrollment"])


@router.post("/v1/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def post_enrollment(body: EnrollmentCreate, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.enroll(db, body.learner_id, body.course_id, body.primary_instructor_id)


@router.get("/v1/enrollments/{enrollment_id}", response_model=EnrollmentOut)
def get_enrollment(enrollment_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    enrollment = service.get_enrollment(db, enrollment_id)
    role = getattr(actor, "role", None)
    if role == "learner" and getattr(actor, "learner_id", None) != enrollment.learner_id:
        raise AppError(404, "NOT_FOUND", "Enrollment was not found.")
    return enrollment


@router.get("/v1/enrollments/{enrollment_id}/balance", response_model=LessonBalance)
def get_balance(enrollment_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    enrollment = service.get_enrollment(db, enrollment_id)
    role = getattr(actor, "role", None)
    if role == "learner" and getattr(actor, "learner_id", None) != enrollment.learner_id:
        raise AppError(404, "NOT_FOUND", "Enrollment was not found.")
    return service.get_lesson_balance(db, enrollment_id)


@router.post("/v1/enrollments/{enrollment_id}/sign", response_model=EnrollmentOut)
def post_sign(enrollment_id: int, body: EnrollmentSign, db: Session = Depends(get_db), actor=Depends(require_roles("learner", "staff"))):
    return service.sign_enrollment(db, enrollment_id, body.signed_name, actor)
