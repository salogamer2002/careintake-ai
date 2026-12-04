"""Patient service layer — shared by the REST API, the dashboard and the voice agent."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models import Patient, utcnow

log = get_logger("patients")

SORTABLE = {"created_at", "updated_at", "last_name", "first_name", "date_of_birth"}


class NotFound(Exception):
    pass


def _active():
    return Patient.deleted_at.is_(None)


def list_patients(
    db: Session,
    *,
    last_name: str | None = None,
    date_of_birth: date | None = None,
    phone_number: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str = "-created_at",
) -> tuple[list[Patient], int]:
    stmt = select(Patient).where(_active())
    if last_name:
        stmt = stmt.where(func.lower(Patient.last_name) == last_name.strip().lower())
    if date_of_birth:
        stmt = stmt.where(Patient.date_of_birth == date_of_birth)
    if phone_number:
        stmt = stmt.where(Patient.phone_number == phone_number)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Patient.first_name).like(like),
                func.lower(Patient.last_name).like(like),
                func.lower(func.coalesce(Patient.email, "")).like(like),
                Patient.phone_number.like(like.replace("-", "")),
                func.lower(Patient.city).like(like),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    desc = sort.startswith("-")
    key = sort.lstrip("-")
    column = getattr(Patient, key if key in SORTABLE else "created_at")
    stmt = stmt.order_by(column.desc() if desc else column.asc()).limit(limit).offset(offset)
    return list(db.scalars(stmt)), total


def get_patient(db: Session, patient_id: uuid.UUID) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.patient_id == patient_id, _active()))
    if not patient:
        raise NotFound(f"Patient {patient_id} not found")
    return patient


def find_by_phone(db: Session, phone: str) -> list[Patient]:
    return list(db.scalars(select(Patient).where(Patient.phone_number == phone, _active()).order_by(Patient.created_at)))


def create_patient(db: Session, data: dict[str, Any], *, source: str = "api") -> Patient:
    data = {k: v for k, v in data.items() if v is not None}
    data.setdefault("preferred_language", "English")
    patient = Patient(**data, source=source)
    db.add(patient)
    db.commit()
    db.refresh(patient)
    log.info("patient.created", extra={"patient_id": str(patient.patient_id), "source": source})
    return patient


def update_patient(db: Session, patient_id: uuid.UUID, changes: dict[str, Any]) -> Patient:
    patient = get_patient(db, patient_id)
    for key, value in changes.items():
        if key == "preferred_language" and value is None:
            value = "English"
        setattr(patient, key, value)
    patient.updated_at = utcnow()
    db.commit()
    db.refresh(patient)
    log.info("patient.updated", extra={"patient_id": str(patient_id), "fields": sorted(changes)})
    return patient


def soft_delete_patient(db: Session, patient_id: uuid.UUID) -> Patient:
    patient = get_patient(db, patient_id)
    patient.deleted_at = utcnow()
    patient.updated_at = patient.deleted_at
    db.commit()
    db.refresh(patient)
    log.info("patient.soft_deleted", extra={"patient_id": str(patient_id)})
    return patient
