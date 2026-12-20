from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import NotFound
from app.modules.billing import service
from app.modules.billing.schemas import DuesPage, InvoiceCreate, InvoiceOut, InvoicePage, PaymentCreate, PaymentResult

router = APIRouter(tags=["billing", "invoices", "dues"])


@router.get("/invoices", response_model=InvoicePage)
def get_invoices(learner_id: int | None = None, status_filter: str | None = Query(default=None, alias="status"), offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "learner"))):
    if actor.role == "learner":
        learner_id = actor.learner_id
    return service.list_invoices(db, learner_id, status_filter, offset, limit)


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def post_invoice(body: InvoiceCreate, db: Session = Depends(get_db), _actor=Depends(require_roles("staff"))):
    return service.create_invoice(db, body)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("owner", "staff", "learner"))):
    invoice = service.get_invoice(db, invoice_id)
    if actor.role == "learner" and invoice.learner_id != actor.learner_id:
        raise NotFound()
    return invoice


@router.post("/invoices/{invoice_id}/payments", response_model=PaymentResult, status_code=status.HTTP_201_CREATED)
def post_payment(invoice_id: int, body: PaymentCreate, idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64), db: Session = Depends(get_db), actor=Depends(require_roles("staff"))):
    return service.record_payment(db, invoice_id, body, idempotency_key, actor)


@router.get("/dues", response_model=DuesPage)
def get_dues(offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff"))):
    return service.get_dues(db, offset, limit)
