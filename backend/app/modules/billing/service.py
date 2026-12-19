import os
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.modules.billing.gst import as_decimal, government_fee as government_fee_line, money, price_line
from app.modules.billing.models import Invoice, InvoiceItem, Payment, invoice_no_seq
from app.modules.billing.schemas import InvoiceCreate, PaymentCreate
from app.modules.crm.models import Course
from app.modules.enrollment.models import Enrollment
from app.modules.learners.models import Learner


def _error(status: int, code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status, code, message, details)


def _invoice_number(db: Session, today: date | None = None) -> str:
    local_date = today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    fiscal_start = local_date.year if local_date.month >= 4 else local_date.year - 1
    fiscal_end = (fiscal_start + 1) % 100
    number = db.execute(text("SELECT nextval('invoice_no_seq')")).scalar_one()
    return f"FG/{fiscal_start}-{fiscal_end:02d}/{number:06d}"


def _configured_government_fee(course: Course) -> Decimal:
    key = {"CAR_LICENCE": "FIRSTGEAR_GOVT_FEE_CAR_LICENCE", "TWO_WHEELER": "FIRSTGEAR_GOVT_FEE_TWO_WHEELER"}.get(course.code)
    if not key:
        return Decimal("0.00")
    return money(os.getenv(key, "0.00"))


def _make_invoice(db: Session, learner_id: int, enrollment_id: int | None, items: list[dict], *, commit: bool = True) -> Invoice:
    taxable = Decimal("0.00")
    cgst = Decimal("0.00")
    sgst = Decimal("0.00")
    govt = Decimal("0.00")
    prepared: list[dict] = []
    for item in items:
        qty = int(item.get("quantity", 1))
        unit = money(item["unit_price"])
        rate = money(item.get("gst_rate", Decimal("18.00")))
        calculation = price_line(unit, qty, rate)
        if item["item_type"] == "govt_fee":
            calculation = government_fee_line(unit * qty)
            govt += calculation.total_amount
        else:
            taxable += calculation.taxable_amount
            cgst += calculation.cgst_amount
            sgst += calculation.sgst_amount
        prepared.append({**item, "quantity": qty, "unit_price": unit, "gst_rate": rate, "gst_amount": calculation.gst_amount, "line_total": calculation.total_amount})
    total = taxable + cgst + sgst + govt
    invoice = Invoice(invoice_no=_invoice_number(db), learner_id=learner_id, enrollment_id=enrollment_id, issue_date=datetime.now(ZoneInfo("Asia/Kolkata")).date(), taxable_amount=taxable, cgst_amount=cgst, sgst_amount=sgst, govt_fee_amount=govt, total_amount=total, amount_paid=Decimal("0.00"), status="unpaid")
    db.add(invoice)
    db.flush()
    for item in prepared:
        db.add(InvoiceItem(invoice_id=invoice.id, item_type=item["item_type"], description=item["description"], quantity=item["quantity"], unit_price=item["unit_price"], gst_rate=Decimal("0.00") if item["item_type"] == "govt_fee" else item["gst_rate"], gst_amount=item["gst_amount"], line_total=item["line_total"], lesson_id=item.get("lesson_id")))
    db.flush()
    if commit:
        db.commit()
        db.refresh(invoice)
    return invoice


def create_invoice(db: Session, body: InvoiceCreate, *, commit: bool = True) -> Invoice:
    learner = db.get(Learner, body.learner_id)
    if learner is None or learner.deleted_at is not None:
        raise _error(404, "NOT_FOUND", "Learner was not found.")
    if body.enrollment_id is None:
        raise _error(422, "ENROLLMENT_REQUIRED", "Choose an enrollment for the course invoice.")
    enrollment = db.scalar(select(Enrollment).where(
        Enrollment.id == body.enrollment_id, Enrollment.learner_id == learner.id,
        Enrollment.status == "active").with_for_update())
    if not enrollment:
        raise _error(404, "NOT_FOUND", "Enrollment was not found.")
    course = db.get(Course, enrollment.course_id)
    item = body.items[0]
    if (len(body.items) != 1 or item.item_type != "course_fee" or item.quantity != 1
            or item.unit_price != enrollment.price_snapshot or item.gst_rate != course.gst_rate
            or course.is_per_lesson):
        raise _error(422, "INVALID_PRICE", "Use the enrolled course rate. Lesson fees are automatic.")
    if db.scalar(select(Invoice.id).where(Invoice.enrollment_id == enrollment.id, Invoice.status != "void")):
        raise _error(409, "INVOICE_EXISTS", "Enrollment already invoiced.")
    return create_course_invoice(db, learner, enrollment, course, commit=commit)


def create_course_invoice(db: Session, learner: Learner, enrollment: Enrollment, course: Course | None = None, *, commit: bool = True) -> Invoice:
    course = course or db.get(Course, enrollment.course_id)
    if course is None:
        raise _error(404, "NOT_FOUND", "Course was not found.")
    if enrollment.learner_id != learner.id or enrollment.course_id != course.id:
        raise _error(409, "INVALID_ENROLLMENT", "Course or learner does not match.")
    items = [] if course.is_per_lesson else [{"item_type": "course_fee", "description": course.name, "quantity": 1, "unit_price": Decimal(enrollment.price_snapshot), "gst_rate": Decimal(course.gst_rate)}]
    govt_fee = _configured_government_fee(course) if course.includes_licence else Decimal("0.00")
    if govt_fee > 0:
        items.append({"item_type": "govt_fee", "description": "Government licence fee (pass-through)", "quantity": 1, "unit_price": govt_fee, "gst_rate": Decimal("0.00")})
    return _make_invoice(db, learner.id, enrollment.id, items, commit=commit)


def get_invoice(db: Session, invoice_id: int) -> Invoice:
    invoice = db.scalar(select(Invoice).options(selectinload(Invoice.items), selectinload(Invoice.payments)).where(Invoice.id == invoice_id))
    if invoice is None:
        raise _error(404, "NOT_FOUND", "Invoice was not found.")
    return invoice


def list_invoices(db: Session, learner_id: int | None = None, status: str | None = None, offset: int = 0, limit: int = 50) -> dict:
    statement = select(Invoice).options(selectinload(Invoice.items), selectinload(Invoice.payments))
    if learner_id is not None:
        statement = statement.where(Invoice.learner_id == learner_id)
    if status:
        statement = statement.where(Invoice.status == status)
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    rows = db.scalars(statement.order_by(Invoice.issue_date.desc(), Invoice.id.desc()).offset(offset).limit(limit)).all()
    return {"items": list(rows), "total": total}


def record_payment(db: Session, invoice_id: int, body: PaymentCreate, idempotency_key: str, actor=None) -> dict:
    existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if existing:
        if existing.invoice_id != invoice_id or existing.amount != body.amount or existing.method != body.method:
            raise _error(409, "IDEMPOTENCY_CONFLICT", "This Idempotency-Key was already used for a different payment.")
        invoice = get_invoice(db, existing.invoice_id)
        return {"payment_id": existing.id, "invoice_id": invoice.id, "amount_paid": invoice.amount_paid, "balance_due": invoice.balance_due, "status": invoice.status}
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    if invoice is None:
        raise _error(404, "NOT_FOUND", "Invoice was not found.")
    # Recheck after acquiring the invoice lock so concurrent identical retries
    # return the first payment even if it has already consumed the balance.
    existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if existing:
        if existing.invoice_id != invoice_id or existing.amount != body.amount or existing.method != body.method:
            raise _error(409, "IDEMPOTENCY_CONFLICT", "This Idempotency-Key was already used for a different payment.")
        return {"payment_id": existing.id, "invoice_id": invoice.id, "amount_paid": invoice.amount_paid, "balance_due": invoice.balance_due, "status": invoice.status}
    if invoice.status == "void":
        raise _error(409, "INVALID_TRANSITION", "A void invoice cannot accept payments.")
    amount = money(body.amount)
    balance = invoice.total_amount - invoice.amount_paid
    if amount > balance:
        raise _error(422, "OVERPAYMENT", "Payment exceeds the remaining invoice balance.", {"balance_due": str(balance)})
    payment = Payment(invoice_id=invoice.id, amount=amount, method=body.method, reference_no=body.reference_no, idempotency_key=idempotency_key, received_by=getattr(actor, "id", None))
    db.add(payment)
    invoice.amount_paid += amount
    invoice.status = "paid" if invoice.amount_paid == invoice.total_amount else "partially_paid"
    try:
        from app.modules.notifications.service import notify_learner
        db.flush()
        notify_learner(db, invoice.learner_id, payment.id, "payment_received", invoice.id)
        db.commit()
        db.refresh(payment)
        db.refresh(invoice)
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
        if existing is None:
            raise _error(409, "PAYMENT_CONFLICT", "Payment could not be recorded; reload and retry.") from exc
        if existing.invoice_id != invoice_id or existing.amount != body.amount or existing.method != body.method:
            raise _error(409, "IDEMPOTENCY_CONFLICT", "Payment key already used.") from exc
        invoice = get_invoice(db, existing.invoice_id)
        return {"payment_id": existing.id, "invoice_id": invoice.id, "amount_paid": invoice.amount_paid, "balance_due": invoice.balance_due, "status": invoice.status}
    return {"payment_id": payment.id, "invoice_id": invoice.id, "amount_paid": invoice.amount_paid, "balance_due": invoice.balance_due, "status": invoice.status}


def get_balance_due(db: Session, learner_id: int) -> Decimal:
    result = db.scalar(select(func.coalesce(func.sum(Invoice.total_amount - Invoice.amount_paid), 0)).where(Invoice.learner_id == learner_id, Invoice.status != "void"))
    return money(result or 0)


def get_dues(db: Session, offset: int = 0, limit: int = 50) -> dict:
    rows = db.execute(select(Learner.id, Learner.full_name, Learner.phone, func.sum(Invoice.total_amount - Invoice.amount_paid).label("due"), func.min(Invoice.issue_date).label("oldest_invoice_date")).join(Invoice, Invoice.learner_id == Learner.id).where(Invoice.status.in_(("unpaid", "partially_paid")), Invoice.total_amount > Invoice.amount_paid).group_by(Learner.id, Learner.full_name, Learner.phone).order_by(func.min(Invoice.issue_date)).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(select(Learner.id).join(Invoice, Invoice.learner_id == Learner.id).where(Invoice.status.in_(("unpaid", "partially_paid")), Invoice.total_amount > Invoice.amount_paid).group_by(Learner.id).subquery())) or 0
    return {"items": [{"learner_id": row.id, "full_name": row.full_name, "phone": row.phone, "due": money(row.due), "oldest_invoice_date": row.oldest_invoice_date} for row in rows], "total": total}


def add_lesson_charge(db: Session, enrollment: Enrollment, lesson) -> InvoiceItem | None:
    lesson_type = getattr(lesson, "lesson_type", None)
    if lesson_type not in {"extra", "refresher"}:
        return None
    course = db.get(Course, enrollment.course_id)
    if course is None:
        raise _error(404, "NOT_FOUND", "Course was not found.")
    existing = db.scalar(select(InvoiceItem).where(InvoiceItem.lesson_id == lesson.id))
    if existing:
        return existing
    unit_price = Decimal(enrollment.price_snapshot) if lesson_type == "refresher" else Decimal(course.extra_lesson_price)
    item_type = "refresher_lesson" if lesson_type == "refresher" else "extra_lesson"
    calculation = price_line(unit_price, 1, course.gst_rate)
    invoice = db.scalar(select(Invoice).where(Invoice.enrollment_id == enrollment.id, Invoice.status.in_(("unpaid", "partially_paid"))).order_by(Invoice.id.desc()).with_for_update())
    if invoice is None:
        invoice = Invoice(invoice_no=_invoice_number(db), learner_id=enrollment.learner_id, enrollment_id=enrollment.id, issue_date=datetime.now(ZoneInfo("Asia/Kolkata")).date(), taxable_amount=Decimal("0.00"), cgst_amount=Decimal("0.00"), sgst_amount=Decimal("0.00"), govt_fee_amount=Decimal("0.00"), total_amount=Decimal("0.00"), amount_paid=Decimal("0.00"), status="unpaid")
        db.add(invoice)
        db.flush()
    item = InvoiceItem(invoice_id=invoice.id, item_type=item_type, description=f"Additional {course.name} lesson", quantity=1, unit_price=unit_price, gst_rate=course.gst_rate, gst_amount=calculation.gst_amount, line_total=calculation.total_amount, lesson_id=lesson.id)
    db.add(item)
    invoice.taxable_amount += calculation.taxable_amount
    invoice.cgst_amount += calculation.cgst_amount
    invoice.sgst_amount += calculation.sgst_amount
    invoice.total_amount += calculation.total_amount
    db.flush()
    return item


def void_lesson_charge(db: Session, enrollment: Enrollment, lesson) -> None:
    item = db.scalar(select(InvoiceItem).join(Invoice).where(Invoice.enrollment_id == enrollment.id, InvoiceItem.lesson_id == lesson.id, InvoiceItem.item_type.in_(("extra_lesson", "refresher_lesson"))).with_for_update())
    if item is None:
        return
    invoice = db.scalar(select(Invoice).where(Invoice.id == item.invoice_id).with_for_update())
    if invoice is None:
        return
    remaining_total = invoice.total_amount - item.line_total
    if invoice.amount_paid > remaining_total:
        raise _error(409, "INVALID_TRANSITION", "This lesson charge cannot be voided because recorded payments would exceed the invoice total.")
    db.delete(item)
    db.flush()
    remaining_items = db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id)).all()
    taxable = Decimal("0.00")
    cgst = Decimal("0.00")
    sgst = Decimal("0.00")
    govt = Decimal("0.00")
    for remaining_item in remaining_items:
        calculation = price_line(remaining_item.unit_price, remaining_item.quantity, remaining_item.gst_rate)
        if remaining_item.item_type == "govt_fee":
            govt += calculation.total_amount
        else:
            taxable += calculation.taxable_amount
            cgst += calculation.cgst_amount
            sgst += calculation.sgst_amount
    invoice.taxable_amount = taxable
    invoice.cgst_amount = cgst
    invoice.sgst_amount = sgst
    invoice.govt_fee_amount = govt
    invoice.total_amount = taxable + cgst + sgst + govt
    invoice.status = "paid" if invoice.amount_paid == invoice.total_amount else "partially_paid" if invoice.amount_paid > 0 else "unpaid"


def get_revenue_summary(db: Session, start: date | None = None, end: date | None = None) -> dict:
    from app.modules.crm.models import Enquiry
    source = select(Enquiry.source).where(Enquiry.learner_id == Invoice.learner_id).order_by(
        Enquiry.id.desc()).limit(1).scalar_subquery()
    statement = select(Payment.amount, Course.name, source).join(Invoice, Invoice.id == Payment.invoice_id).join(Enrollment, Enrollment.id == Invoice.enrollment_id, isouter=True).join(Course, Course.id == Enrollment.course_id, isouter=True).where(Invoice.status != "void")
    if start:
        statement = statement.where(func.date(Payment.paid_at) >= start)
    if end:
        statement = statement.where(func.date(Payment.paid_at) <= end)
    total = Decimal("0.00")
    by_course: dict[str, Decimal] = {}
    by_source: dict[str, Decimal] = {}
    for amount, course_name, source in db.execute(statement):
        amount = money(amount)
        total += amount
        course_key = course_name or "Other"
        source_key = source or "unknown"
        by_course[course_key] = by_course.get(course_key, Decimal("0.00")) + amount
        by_source[source_key] = by_source.get(source_key, Decimal("0.00")) + amount
    return {"total": total, "by_course": by_course, "by_source": by_source}
