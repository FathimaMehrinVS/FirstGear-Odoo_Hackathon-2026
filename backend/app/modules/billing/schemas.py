from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

PaymentMethod = Literal["cash", "card", "upi"]
InvoiceStatus = Literal["unpaid", "partially_paid", "paid", "void"]


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    item_type: str
    description: str
    quantity: int
    unit_price: Decimal
    gst_rate: Decimal
    gst_amount: Decimal
    line_total: Decimal


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_id: int
    amount: Decimal
    method: str
    reference_no: str | None
    paid_at: datetime


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_no: str
    learner_id: int
    enrollment_id: int | None
    issue_date: date
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    govt_fee_amount: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    status: str
    items: list[InvoiceItemOut] = Field(default_factory=list)
    payments: list[PaymentOut] = Field(default_factory=list)


class InvoicePage(BaseModel):
    items: list[InvoiceOut]
    total: int


class PaymentCreate(BaseModel):
    amount: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=2)
    method: PaymentMethod
    reference_no: str | None = Field(default=None, max_length=60)


class PaymentResult(BaseModel):
    payment_id: int
    invoice_id: int
    amount_paid: Decimal
    balance_due: Decimal
    status: InvoiceStatus


class DuesItem(BaseModel):
    learner_id: int
    full_name: str
    phone: str
    due: Decimal
    oldest_invoice_date: date


class DuesPage(BaseModel):
    items: list[DuesItem]
    total: int


class RevenueSummary(BaseModel):
    total: Decimal = Decimal("0.00")
    by_source: dict[str, Decimal] = Field(default_factory=dict)
    by_course: dict[str, Decimal] = Field(default_factory=dict)


class InvoiceItemCreate(BaseModel):
    item_type: Literal["course_fee", "extra_lesson", "refresher_lesson", "licence_service", "govt_fee"]
    description: str = Field(min_length=2, max_length=200)
    quantity: int = Field(default=1, ge=1)
    unit_price: Decimal = Field(ge=Decimal("0"), max_digits=10, decimal_places=2)
    gst_rate: Decimal = Field(default=Decimal("18.00"), ge=Decimal("0"), max_digits=5, decimal_places=2)


class InvoiceCreate(BaseModel):
    learner_id: int
    enrollment_id: int | None = None
    items: list[InvoiceItemCreate] = Field(min_length=1)
