"""REST API: patients (required), plus calls, appointments, stats and system endpoints."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import get_db
from app.models import Appointment, CallSession, Patient
from app.schemas import (
    AppointmentCreate, AppointmentOut, CallOut, PatientCreate, PatientOut, PatientUpdate,
)
from app.services import appointments as appt_service
from app.services import patients as svc
from app.services.validation import FieldError, date_of_birth as parse_dob, us_phone


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = get_settings().api_key
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header")


def ok(data, status: int = 200, meta: dict | None = None):
    body = {"data": data, "error": None}
    if meta is not None:
        body["meta"] = meta
    return body


public = APIRouter(tags=["system"])
api = APIRouter(dependencies=[Depends(require_api_key)])


# ─────────────────────────────── system ───────────────────────────────

@public.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        # A real table read (not just SELECT 1): the daily Vercel cron hits /health, and this counts as
        # database activity, so the free-tier Supabase project is never auto-paused for inactivity.
        db.execute(text("SELECT count(*) FROM patients"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    s = get_settings()
    status = "ok" if db_ok else "degraded"
    return {"data": {"status": status, "database": "ok" if db_ok else "unreachable", "version": s.app_version,
                     "environment": s.environment, "time": datetime.now(timezone.utc).isoformat()},
            "error": None if db_ok else {"code": "DB_UNAVAILABLE", "message": "Database unreachable", "details": []}}


@public.get("/config/public")
def public_config():
    """Non-secret values the dashboard needs (phone number, Vapi *public* key)."""
    s = get_settings()
    return ok({"phone_number": s.public_phone_number, "vapi_public_key": s.vapi_public_key,
               "vapi_assistant_id": s.vapi_assistant_id, "voice_stack": s.voice_stack,
               "agent_name": "Ava", "version": s.app_version, "auth_required": bool(s.api_key)})


# ─────────────────────────────── patients ─────────────────────────────

@api.get("/patients", tags=["patients"], summary="List active patients")
def list_patients(
    last_name: str | None = Query(None, max_length=50),
    date_of_birth: str | None = Query(None, description="MM/DD/YYYY or YYYY-MM-DD"),
    phone_number: str | None = Query(None, description="Any format; normalised to 10 digits"),
    q: str | None = Query(None, max_length=100, description="Free-text search (name, email, phone, city)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    sort: str = Query("-created_at", pattern=r"^-?(created_at|updated_at|last_name|first_name|date_of_birth)$"),
    db: Session = Depends(get_db),
):
    try:
        dob = parse_dob(date_of_birth) if date_of_birth else None
        phone = us_phone(phone_number) if phone_number else None
    except FieldError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    rows, total = svc.list_patients(db, last_name=last_name, date_of_birth=dob, phone_number=phone, q=q,
                                    limit=limit, offset=offset, sort=sort)
    return ok([PatientOut.model_validate(p).model_dump(mode="json") for p in rows],
              meta={"total": total, "limit": limit, "offset": offset})


@api.get("/patients/{patient_id}", tags=["patients"], summary="Get one patient")
def get_patient(patient_id: uuid.UUID, db: Session = Depends(get_db)):
    return ok(PatientOut.model_validate(svc.get_patient(db, patient_id)).model_dump(mode="json"))


@api.post("/patients", status_code=201, tags=["patients"], summary="Create a patient")
def create_patient(body: PatientCreate, db: Session = Depends(get_db), x_client: str | None = Header(default=None)):
    source = "dashboard" if x_client == "dashboard" else "api"
    patient = svc.create_patient(db, body.model_dump(), source=source)
    return ok(PatientOut.model_validate(patient).model_dump(mode="json"))


@api.put("/patients/{patient_id}", tags=["patients"], summary="Update a patient (partial)")
def update_patient(patient_id: uuid.UUID, body: PatientUpdate, db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Request body must include at least one field to update")
    return ok(PatientOut.model_validate(svc.update_patient(db, patient_id, changes)).model_dump(mode="json"))


@api.delete("/patients/{patient_id}", tags=["patients"], summary="Soft-delete a patient")
def delete_patient(patient_id: uuid.UUID, db: Session = Depends(get_db)):
    return ok(PatientOut.model_validate(svc.soft_delete_patient(db, patient_id)).model_dump(mode="json"))


@api.get("/patients/{patient_id}/calls", tags=["patients"], summary="Calls & transcripts linked to a patient")
def patient_calls(patient_id: uuid.UUID, db: Session = Depends(get_db)):
    svc.get_patient(db, patient_id)
    rows = db.scalars(select(CallSession).where(CallSession.patient_id == patient_id).order_by(CallSession.started_at.desc()))
    return ok([CallOut.model_validate(c).model_dump(mode="json") for c in rows])


# ─────────────────────────────── calls ────────────────────────────────

@api.get("/calls", tags=["calls"], summary="Call history")
def list_calls(limit: int = Query(50, ge=1, le=200), outcome: str | None = None, db: Session = Depends(get_db)):
    stmt = select(CallSession).order_by(CallSession.started_at.desc()).limit(limit)
    if outcome:
        stmt = stmt.where(CallSession.outcome == outcome)
    return ok([CallOut.model_validate(c).model_dump(mode="json") for c in db.scalars(stmt)])


@api.get("/calls/{call_id}", tags=["calls"], summary="One call with live draft, transcript and tool events")
def get_call(call_id: str, db: Session = Depends(get_db)):
    call = db.get(CallSession, call_id)
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")
    return ok(CallOut.model_validate(call).model_dump(mode="json"))


# ─────────────────────────────── appointments ─────────────────────────

@api.get("/appointments", tags=["appointments"])
def list_appointments(db: Session = Depends(get_db)):
    rows = db.scalars(select(Appointment).order_by(Appointment.slot_start))
    out = []
    for a in rows:
        item = AppointmentOut.model_validate(a).model_dump(mode="json")
        item["slot_start"] = appt_service.to_local(a.slot_start).isoformat()
        p = db.get(Patient, a.patient_id)
        item["patient_name"] = f"{p.first_name} {p.last_name}" if p else None
        out.append(item)
    return ok(out)


@api.get("/appointments/slots", tags=["appointments"], summary="Mock availability")
def slots(preference: str | None = None, db: Session = Depends(get_db)):
    return ok(appt_service.available_slots(db, preference=preference, limit=8))


@api.post("/appointments", status_code=201, tags=["appointments"])
def create_appointment(body: AppointmentCreate, db: Session = Depends(get_db)):
    svc.get_patient(db, body.patient_id)
    try:
        appt = appt_service.book(db, patient_id=body.patient_id, slot_id=body.slot_id, reason=body.reason, call_id=None)
    except appt_service.SlotUnavailable as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return ok(AppointmentOut.model_validate(appt).model_dump(mode="json"))


# ─────────────────────────────── stats ────────────────────────────────

@api.get("/stats", tags=["dashboard"], summary="Real, database-derived dashboard metrics")
def stats(db: Session = Depends(get_db)):
    active = Patient.deleted_at.is_(None)
    now = datetime.now(timezone.utc)
    today = now.date()
    patients = list(db.scalars(select(Patient).where(active)))
    calls = list(db.scalars(select(CallSession)))
    ended = [c for c in calls if c.status == "ended"]
    successful = [c for c in calls if c.outcome in ("registered", "updated")]
    durations = [c.duration_seconds for c in ended if c.duration_seconds]

    def day_of(dt: datetime) -> date:
        return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).date()

    by_day = Counter(day_of(p.created_at) for p in patients)
    calls_by_day = Counter(day_of(c.started_at) for c in calls)
    trend = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        trend.append({"date": d.isoformat(), "registrations": by_day.get(d, 0), "calls": calls_by_day.get(d, 0)})

    return ok({
        "total_patients": len(patients),
        "registrations_today": by_day.get(today, 0),
        "voice_registrations": sum(1 for p in patients if p.source == "voice"),
        "seed_patients": sum(1 for p in patients if p.source == "seed"),
        "total_calls": len(calls),
        "active_calls": sum(1 for c in calls if c.status == "in_progress"),
        "successful_calls": len(successful),
        "completion_rate": round(len(successful) / len(ended) * 100, 1) if ended else None,
        "avg_call_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        "outcomes": dict(Counter(c.outcome for c in calls)),
        "sources": dict(Counter(p.source for p in patients)),
        "languages": dict(Counter(p.preferred_language for p in patients)),
        "states": dict(Counter(p.state for p in patients).most_common(6)),
        "appointments": db.scalar(select(func.count()).select_from(Appointment)) or 0,
        "trend": trend,
    })
