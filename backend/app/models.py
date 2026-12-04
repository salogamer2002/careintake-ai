"""ORM models.

Schema design notes
-------------------
* `patients` mirrors the assessment's demographic model exactly, with native
  DATE / TIMESTAMPTZ / UUID types and CHECK constraints so the database itself
  rejects malformed rows even if a bug slips past the service layer.
* Soft delete (`deleted_at`) — rows are never physically removed by the API.
* `call_sessions` holds the per-call registration *draft* server-side. The LLM
  never "remembers" patient data on its own: every field it hears is pushed to
  the backend, validated deterministically and stored here. This makes the
  flow resilient to restarts, multiple workers and dropped calls, and is what
  lets us enforce "read back before save" in code rather than in the prompt.
"""
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

SEX_VALUES = ("Male", "Female", "Other", "Decline to Answer")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("length(first_name) BETWEEN 1 AND 50", name="ck_first_name_len"),
        CheckConstraint("length(last_name) BETWEEN 1 AND 50", name="ck_last_name_len"),
        CheckConstraint("sex IN ('Male','Female','Other','Decline to Answer')", name="ck_sex_enum"),
        CheckConstraint("length(phone_number) = 10", name="ck_phone_len"),
        CheckConstraint("length(state) = 2", name="ck_state_len"),
        CheckConstraint("length(zip_code) IN (5, 10)", name="ck_zip_len"),
        CheckConstraint("length(city) BETWEEN 1 AND 100", name="ck_city_len"),
        CheckConstraint(
            "emergency_contact_phone IS NULL OR length(emergency_contact_phone) = 10",
            name="ck_ec_phone_len",
        ),
        Index("ix_patients_last_name_lower", "last_name"),
        Index("ix_patients_phone", "phone_number"),
        Index("ix_patients_dob", "date_of_birth"),
        Index("ix_patients_deleted_at", "deleted_at"),
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    date_of_birth: Mapped[date] = mapped_column(Date)
    sex: Mapped[str] = mapped_column(String(20))
    phone_number: Mapped[str] = mapped_column(String(10))
    email: Mapped[str | None] = mapped_column(String(254))
    address_line_1: Mapped[str] = mapped_column(String(200))
    address_line_2: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(2))
    zip_code: Mapped[str] = mapped_column(String(10))
    insurance_provider: Mapped[str | None] = mapped_column(String(100))
    insurance_member_id: Mapped[str | None] = mapped_column(String(30))
    preferred_language: Mapped[str] = mapped_column(String(50), default="English")
    emergency_contact_name: Mapped[str | None] = mapped_column(String(100))
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(20), default="api")  # voice | api | dashboard | seed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CallSession(Base):
    __tablename__ = "call_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # provider call id
    provider: Mapped[str] = mapped_column(String(20), default="vapi")
    channel: Mapped[str] = mapped_column(String(20), default="phone")  # phone | web
    caller_number: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="in_progress")  # in_progress | ended
    # registered | updated | incomplete | failed | in_progress
    outcome: Mapped[str] = mapped_column(String(20), default="in_progress")
    stage: Mapped[str] = mapped_column(String(32), default="collecting")
    mode: Mapped[str] = mapped_column(String(10), default="create")  # create | update
    draft: Mapped[dict] = mapped_column(JSON, default=dict)
    draft_revision: Mapped[int] = mapped_column(Integer, default=0)
    reviewed_revision: Mapped[int | None] = mapped_column(Integer)  # revision that was read back
    saved_revision: Mapped[int | None] = mapped_column(Integer)  # idempotency marker
    duplicate_candidate_ids: Mapped[list] = mapped_column(JSON, default=list)
    target_patient_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # for updates
    patient_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("patients.patient_id"))
    language: Mapped[str] = mapped_column(String(20), default="English")
    transcript: Mapped[list] = mapped_column(JSON, default=list)
    events: Mapped[list] = mapped_column(JSON, default=list)
    summary: Mapped[str | None] = mapped_column(Text)
    ended_reason: Mapped[str | None] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # One booking per slot per provider: the DB, not the app, prevents double booking.
        UniqueConstraint("provider_name", "slot_start", name="uq_provider_slot"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.patient_id"))
    provider_name: Mapped[str] = mapped_column(String(80))
    slot_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30)
    reason: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="booked")
    call_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
