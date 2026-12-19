from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.modules.crm import service
from app.modules.crm.schemas import ConvertOut, ConvertRequest, CourseOut, EnquiryCreate, EnquiryOut, EnquiryPage, EnquiryUpdate, TrialOut, TrialRequest, FrontOfficeSummaryOut

router = APIRouter(tags=["crm", "courses"])


@router.get("/front-office/summary", response_model=FrontOfficeSummaryOut)
def get_front_office_summary(db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.front_office_summary(db)


@router.get("/courses", response_model=list[CourseOut])
def get_courses(db: Session = Depends(get_db)):
    return service.list_courses(db)


@router.get("/enquiries", response_model=EnquiryPage)
def get_enquiries(status_filter: str | None = Query(default=None, alias="status"), source: str | None = None, search: str | None = None, offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.list_enquiries(db, status_filter, source, search, offset, limit)


@router.post("/enquiries", response_model=EnquiryOut, status_code=status.HTTP_201_CREATED)
def post_enquiry(body: EnquiryCreate, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff"))):
    return service.create_enquiry(db, body, actor)


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryOut)
def patch_enquiry(enquiry_id: int, body: EnquiryUpdate, db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.update_enquiry(db, enquiry_id, body.model_dump(exclude_unset=True))


@router.post("/enquiries/{enquiry_id}/trial", response_model=TrialOut, status_code=status.HTTP_201_CREATED)
def post_trial(enquiry_id: int, body: TrialRequest,
               idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64),
               db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff"))):
    return service.book_trial(db, enquiry_id, body, actor, idempotency_key)


@router.post("/enquiries/{enquiry_id}/convert", response_model=ConvertOut, status_code=status.HTTP_201_CREATED)
def post_convert(enquiry_id: int, body: ConvertRequest, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff"))):
    return service.convert_enquiry(db, enquiry_id, body, actor)
