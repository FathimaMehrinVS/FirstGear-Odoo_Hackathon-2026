from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class LearnerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=10, max_length=15)
    email: str | None = None
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other)$")
    address: str | None = None
    pickup_address: str | None = None
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_phone: str | None = Field(default=None, max_length=15)
    prefers_female_instructor: bool = False

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        digits = "".join(character for character in value if character.isdigit())
        if len(digits) not in (10, 12) or (len(digits) == 12 and not digits.startswith("91")):
            raise ValueError("Enter a valid Indian phone number.")
        return digits[-10:]


class LearnerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=10, max_length=15)
    email: str | None = None
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other)$")
    address: str | None = None
    pickup_address: str | None = None
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_phone: str | None = Field(default=None, max_length=15)
    prefers_female_instructor: bool | None = None


class ParentLinkOut(BaseModel):
    learner_id: int
    token: str
    path: str


class LearnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None
    full_name: str
    phone: str
    email: str | None
    date_of_birth: date | None
    gender: str | None
    address: str | None
    pickup_address: str | None
    guardian_name: str | None
    guardian_phone: str | None
    prefers_female_instructor: bool
    status: str
    created_at: datetime


class LearnerPage(BaseModel):
    items: list[LearnerOut]
    total: int


class HistoryItem(BaseModel):
    kind: str
    title: str
    detail: str | None = None
    occurred_at: datetime


class LearnerHistoryOut(BaseModel):
    learner_id: int
    items: list[HistoryItem]


class ParentLearnerOut(BaseModel):
    full_name: str
    course: str | None = None
    next_lesson: datetime | None = None


class ParentProgressOut(BaseModel):
    skill: str
    rating: int
    lesson_date: date | None = None
    remarks: str | None = None


class ParentInvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_no: str
    issue_date: date
    total_amount: Decimal
    amount_paid: Decimal
    status: str


class ParentViewOut(BaseModel):
    learner: ParentLearnerOut
    balance: dict[str, int | str] = Field(default_factory=dict)
    progress: list[ParentProgressOut] = Field(default_factory=list)
    licence: dict[str, str | None] | None = None
    due: str | None = None
    invoices: list[ParentInvoiceOut] = Field(default_factory=list)
