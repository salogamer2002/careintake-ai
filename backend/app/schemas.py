"""API request/response schemas and the shared response envelope."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.services.validation import validate_fields

T = TypeVar("T")


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class Envelope(BaseModel, Generic[T]):
    """Every response: `{"data": ..., "error": null}` or `{"data": null, "error": {...}}`."""
    data: T | None = None
    error: ErrorBody | None = None
    meta: dict[str, Any] | None = None


class FieldValidationError(Exception):
    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        super().__init__("Invalid patient information")


SexLiteral = Literal["Male", "Female", "Other", "Decline to Answer"]


class _PatientInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    _partial: bool = False

    @model_validator(mode="before")
    @classmethod
    def _run_shared_validators(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        partial = cls is PatientUpdate
        known = {k: v for k, v in values.items() if k in cls.model_fields}
        clean, errors = validate_fields(known, partial=partial)
        if errors:
            raise FieldValidationError(errors)
        return {**values, **clean}


class PatientCreate(_PatientInput):
    first_name: str
    last_name: str
    date_of_birth: date = Field(description="Accepts MM/DD/YYYY or YYYY-MM-DD; returned as YYYY-MM-DD")
    sex: SexLiteral
    phone_number: str = Field(description="10-digit U.S. number; punctuation and +1 are stripped")
    email: str | None = None
    address_line_1: str
    address_line_2: str | None = None
    city: str
    state: str = Field(description="2-letter USPS code; full state names are accepted")
    zip_code: str
    insurance_provider: str | None = None
    insurance_member_id: str | None = None
    preferred_language: str | None = "English"
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "first_name": "Jane", "last_name": "Doe", "date_of_birth": "03/15/1992", "sex": "Female",
                "phone_number": "(202) 555-0147", "email": "jane.doe@example.com",
                "address_line_1": "1600 Pennsylvania Ave NW", "city": "Washington", "state": "DC",
                "zip_code": "20500", "insurance_provider": "Aetna", "insurance_member_id": "W123456789",
            }
        },
    )


class PatientUpdate(_PatientInput):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    sex: SexLiteral | None = None
    phone_number: str | None = None
    email: str | None = None
    address_line_1: str | None = None
    address_line_2: str | None = None
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None
    insurance_provider: str | None = None
    insurance_member_id: str | None = None
    preferred_language: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None


class PatientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    patient_id: uuid.UUID
    first_name: str
    last_name: str
    date_of_birth: date
    sex: str
    phone_number: str
    email: str | None
    address_line_1: str
    address_line_2: str | None
    city: str
    state: str
    zip_code: str
    insurance_provider: str | None
    insurance_member_id: str | None
    preferred_language: str
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    source: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class CallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider: str
    channel: str
    caller_number: str | None
    status: str
    outcome: str
    stage: str
    mode: str
    draft: dict
    draft_revision: int
    reviewed_revision: int | None
    patient_id: uuid.UUID | None
    language: str
    transcript: list
    events: list
    summary: str | None
    ended_reason: str | None
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: float | None


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_id: uuid.UUID
    slot_id: str = Field(description="Slot id from GET /appointments/slots")
    reason: str | None = Field(default=None, max_length=200)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    patient_id: uuid.UUID
    provider_name: str
    slot_start: datetime
    duration_minutes: int
    reason: str | None
    status: str
    call_id: str | None
    created_at: datetime
