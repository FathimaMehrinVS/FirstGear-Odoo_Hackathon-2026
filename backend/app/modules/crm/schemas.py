from datetime import date, datetime
from decimal import Decimal
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Source = Literal["call", "walk_in", "whatsapp"]
EnquiryStatus = Literal["new", "contacted", "trial_scheduled", "trial_done", "converted", "lost"]


def normalize_email(value: str | None) -> str | None:
    if value is None:
        return None
    address = value.strip().lower()
    if len(address) > 160 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
        raise ValueError("Enter a valid email address.")
    return address


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    vehicle_type: str
    price: Decimal
    is_per_lesson: bool
    lesson_count: int | None
    lesson_minutes: int
    simulator_sessions: int
    includes_licence: bool
    includes_pickup: bool
    extra_lesson_price: Decimal
    gst_rate: Decimal
    min_age: int
    is_active: bool


class EnquiryCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=10, max_length=15)
    email: str | None = Field(default=None, max_length=160)
    source: Source
    course_id: int | None = None
    has_learner_licence: bool = False
    preferred_time: str | None = Field(default=None, max_length=40)
    pickup_address: str | None = None
    wants_trial: bool = False
    follow_up_on: date | None = None
    notes: str | None = None

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        digits = "".join(character for character in value if character.isdigit())
        if len(digits) not in (10, 12) or (len(digits) == 12 and not digits.startswith("91")):
            raise ValueError("Enter a valid Indian phone number.")
        return digits[-10:]

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return normalize_email(value)


class EnquiryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=10, max_length=15)
    email: str | None = Field(default=None, max_length=160)
    source: Source | None = None
    preferred_time: str | None = Field(default=None, max_length=40)
    follow_up_on: date | None = None
    lost_reason: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    status: EnquiryStatus | None = None

    @field_validator("phone")
    @classmethod
    def normalize_optional_phone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        digits = "".join(character for character in value if character.isdigit())
        if len(digits) not in (10, 12) or (len(digits) == 12 and not digits.startswith("91")):
            raise ValueError("Enter a valid Indian phone number.")
        return digits[-10:]

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str | None) -> str | None:
        return normalize_email(value)

    @field_validator("status")
    @classmethod
    def status_must_be_present(cls, value: EnquiryStatus | None) -> EnquiryStatus | None:
        if value is None:
            raise ValueError("Status cannot be null.")
        return value


class EnquiryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    phone: str
    email: str | None
    source: str
    course_id: int | None
    has_learner_licence: bool
    preferred_time: str | None
    pickup_address: str | None
    wants_trial: bool
    status: str
    follow_up_on: date | None
    lost_reason: str | None
    learner_id: int | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class EnquiryPage(BaseModel):
    items: list[EnquiryOut]
    total: int


class TrialRequest(BaseModel):
    starts_at: datetime
    prefers_female_instructor: bool = False
    date_of_birth: date | None = None
    pickup_address: str | None = None


class TrialOut(BaseModel):
    enquiry_id: int
    status: EnquiryStatus
    learner_id: int
    lesson_id: int


class ConvertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course_id: int | None = None
    primary_instructor_id: int | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=10, max_length=15)
    email: str | None = Field(default=None, max_length=160)

    @field_validator("phone")
    @classmethod
    def normalize_conversion_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = "".join(character for character in value if character.isdigit())
        if len(digits) not in (10, 12) or (len(digits) == 12 and not digits.startswith("91")):
            raise ValueError("Enter a valid Indian phone number.")
        return digits[-10:]

    @field_validator("email")
    @classmethod
    def validate_conversion_email(cls, value: str | None) -> str | None:
        return normalize_email(value)


class ConvertOut(BaseModel):
    learner_id: int
    enrollment_id: int
    invoice_id: int
    licence_application_id: int | None = None
    activation_state: str
    balance: dict[str, int]


class FrontOfficeRecentEnquiryOut(BaseModel):
    id: int
    full_name: str
    phone: str
    course: str | None = None
    source: str
    status: str
    created_at: datetime
    trial_at: datetime | None = None


class FrontOfficeSummaryOut(BaseModel):
    enquiries_this_month: int
    trials_this_week: int
    outstanding_total: Decimal
    learners_with_dues: int
    collected_this_month: Decimal
    recent_enquiries: list[FrontOfficeRecentEnquiryOut]
