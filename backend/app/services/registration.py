"""Voice registration engine — the deterministic half of the agent.

The LLM is responsible for *language* (understanding the caller, phrasing
questions). This module is responsible for *truth*: what has been collected,
whether it is valid, whether it was read back, and whether it was saved.

Conversation state machine (persisted on `CallSession.stage`):

    collecting ──(all required valid)──▶ optional_offer ──▶ reviewing
        ▲                                                     │
        └────────────── any field changes ◀───────────────────┤
                                                              ▼ (caller confirms
    scheduling ◀── saved ◀──────────── submit_registration ◀──  same revision)

Guarantees enforced here, independent of the prompt:
  1. A field is stored only if it passes the same validators as the REST API.
  2. Nothing is saved until `review_registration` has produced a read-back of
     the *exact* current draft revision — any later edit invalidates it.
  3. Saving is idempotent per revision (webhook retries never duplicate rows).
  4. The caller is told "success" only after the DB commit returns.
  5. After a save, further corrections update the same patient (no duplicates).
"""
from __future__ import annotations

import time
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import CallSession, Patient, utcnow
from app.services import appointments as appt_service
from app.services import patients as patient_service
from app.services.validation import ALL_FIELDS, OPTIONAL_FIELDS, REQUIRED_FIELDS, US_STATES, validate_fields

log = get_logger("registration")

FIELD_LABELS = {
    "first_name": "first name", "last_name": "last name", "date_of_birth": "date of birth",
    "sex": "sex", "phone_number": "phone number", "address_line_1": "street address",
    "city": "city", "state": "state", "zip_code": "ZIP code", "email": "email",
    "address_line_2": "apartment or unit", "insurance_provider": "insurance provider",
    "insurance_member_id": "insurance member ID", "preferred_language": "preferred language",
    "emergency_contact_name": "emergency contact name", "emergency_contact_phone": "emergency contact phone",
}

SAVE_ATTEMPTS = 2


# ───────────────────────────── session helpers ─────────────────────────────

def get_or_create_session(db: Session, call_id: str, *, caller_number: str | None = None, channel: str | None = None) -> CallSession:
    session = db.get(CallSession, call_id)
    if session is None:
        session = CallSession(id=call_id, caller_number=caller_number, channel=channel or "phone", draft={}, transcript=[], events=[])
        db.add(session)
        db.commit()
    else:
        changed = False
        if caller_number and not session.caller_number:
            session.caller_number, changed = caller_number, True
        if channel and session.channel != channel and session.status == "in_progress" and not session.events:
            session.channel, changed = channel, True
        if changed:
            db.commit()
    return session


def _event(session: CallSession, tool: str, ok: bool, detail: str, ms: float | None = None) -> None:
    events = list(session.events or [])
    events.append({"ts": utcnow().isoformat(), "tool": tool, "ok": ok, "detail": detail, "ms": ms})
    session.events = events[-150:]


def _serialise(value: Any) -> Any:
    return value.isoformat() if isinstance(value, (date, datetime)) else value


def _missing_required(draft: dict) -> list[str]:
    return [f for f in REQUIRED_FIELDS if not draft.get(f)]


# ───────────────────────────── speech formatting ───────────────────────────

_ORD = {1: "st", 2: "nd", 3: "rd"}


def _spoken_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    suffix = "th" if 11 <= d.day <= 13 else _ORD.get(d.day % 10, "th")
    return f"{d.strftime('%B')} {d.day}{suffix}, {d.year}"


def _spoken_digits(digits: str) -> str:
    if len(digits) == 10:
        return f"{' '.join(digits[:3])}, {' '.join(digits[3:6])}, {' '.join(digits[6:])}"
    return " ".join(digits.replace("-", " dash "))


def _spoken_email(value: str) -> str:
    return value.replace("@", " at ").replace(".", " dot ")


def build_readback(draft: dict) -> str:
    """A natural, grouped read-back that's easy to follow over the phone."""
    parts = []
    name = f"{draft.get('first_name', '')} {draft.get('last_name', '')}".strip()
    if name:
        parts.append(f"{name}, last name spelled {'-'.join(draft.get('last_name', '').upper())}")
    if draft.get("date_of_birth"):
        parts.append(f"Born {_spoken_date(draft['date_of_birth'])}")
    if draft.get("sex"):
        parts.append("Sex: declined to answer" if draft["sex"] == "Decline to Answer" else draft["sex"])
    if draft.get("phone_number"):
        parts.append(f"Phone number {_spoken_digits(draft['phone_number'])}")
    addr = draft.get("address_line_1")
    if addr:
        line2 = f", {draft['address_line_2']}" if draft.get("address_line_2") else ""
        state_name = US_STATES.get(draft.get("state", ""), draft.get("state", ""))
        parts.append(f"Address {addr}{line2}, {draft.get('city', '')}, {state_name}, {_spoken_digits(draft.get('zip_code', ''))}")
    if draft.get("email"):
        parts.append(f"Email: {_spoken_email(draft['email'])}")
    if draft.get("insurance_provider") or draft.get("insurance_member_id"):
        mid = f", member ID {' '.join(draft['insurance_member_id'])}" if draft.get("insurance_member_id") else ""
        parts.append(f"Insurance: {draft.get('insurance_provider') or 'provider not given'}{mid}")
    if draft.get("emergency_contact_name") or draft.get("emergency_contact_phone"):
        ph = f" at {_spoken_digits(draft['emergency_contact_phone'])}" if draft.get("emergency_contact_phone") else ""
        parts.append(f"Emergency contact: {draft.get('emergency_contact_name') or 'name not given'}{ph}")
    if draft.get("preferred_language") and draft["preferred_language"] != "English":
        parts.append(f"Preferred language: {draft['preferred_language']}")
    return ". ".join(parts) + "."


# ───────────────────────────── tool implementations ────────────────────────

def update_patient_info(db: Session, session: CallSession, args: dict[str, Any]) -> dict:
    """Merge newly heard fields into the draft after deterministic validation."""
    conv_lang = args.pop("conversation_language", None)
    if conv_lang:
        session.language = str(conv_lang)[:20].title()

    raw = {k: v for k, v in args.items() if k in ALL_FIELDS and v not in (None, "")}
    clean, errors = validate_fields(raw, partial=True)

    draft = dict(session.draft or {})
    changed = {k: _serialise(v) for k, v in clean.items() if draft.get(k) != _serialise(v)}
    draft.update(changed)

    result: dict[str, Any] = {}
    if changed:
        session.draft = draft
        session.draft_revision += 1
        if session.stage in ("reviewing", "saved", "scheduling"):
            result["note"] = "Information changed, so the previous read-back no longer applies. Call review_registration again before saving."
        # A correction after saving becomes an update of that same patient record.
        if session.patient_id and session.mode == "create":
            session.mode, session.target_patient_id = "update", session.patient_id

    # Bonus: duplicate detection the moment we learn the phone number.
    if "phone_number" in changed and session.mode == "create" and not session.patient_id:
        matches = patient_service.find_by_phone(db, draft["phone_number"])
        session.duplicate_candidate_ids = [str(p.patient_id) for p in matches]
        if matches:
            names = [f"{p.first_name} {p.last_name}" for p in matches]
            result["existing_record"] = {
                "names": names,
                "instruction": (
                    f"Say: 'It looks like we already have a record for {names[0]}"
                    + (" and others" if len(names) > 1 else "")
                    + ". Would you like to update your information instead?' If yes, ask for their date of birth "
                    "to verify, then call use_existing_record. If no, continue a new registration."
                ),
            }

    missing = _missing_required(draft)
    if not missing and session.stage == "collecting":
        session.stage = "optional_offer"
    elif missing and session.stage == "optional_offer":
        session.stage = "collecting"

    _event(session, "update_patient_info", not errors, f"saved={sorted(changed)} rejected={sorted(errors)}")
    db.commit()

    result.update({
        "saved_fields": {k: v for k, v in changed.items()},
        "invalid_fields": {k: {"reason": v, "action": f"Briefly explain and ask again for just the {FIELD_LABELS[k]}."} for k, v in errors.items()},
        "missing_required_fields": [FIELD_LABELS[f] for f in missing],
        # Explicit memory for the LLM: never re-ask or re-confirm these mid-call (the read-back covers them).
        "already_collected_do_not_ask_again": [FIELD_LABELS[f] for f in ALL_FIELDS if (session.draft or {}).get(f)],
        "next_step": _next_step(session, missing, errors),
    })
    return result


def _next_step(session: CallSession, missing: list[str], errors: dict) -> str:
    if errors:
        return "Re-ask only for the invalid field(s) above. Keep everything else."
    if missing:
        return (f"Briefly acknowledge (no read-back, no re-confirming) and ask for the next item. "
                f"Still needed: {', '.join(FIELD_LABELS[f] for f in missing)}.")
    if session.stage == "optional_offer":
        return ("All required details are collected. Offer the optional items once: insurance, emergency contact, "
                "email, and preferred language. If they decline, call review_registration.")
    return "When the caller has nothing more to add, call review_registration."


def use_existing_record(db: Session, session: CallSession, args: dict[str, Any]) -> dict:
    """Verify a returning caller by date of birth, then switch the call to 'update' mode."""
    candidates = [uuid.UUID(c) for c in (session.duplicate_candidate_ids or [])]
    if not candidates:
        return {"verified": False, "message": "There is no existing record to update for this phone number."}
    clean, errors = validate_fields({"date_of_birth": args.get("date_of_birth")}, partial=True)
    if errors:
        return {"verified": False, "message": errors["date_of_birth"]}
    match: Patient | None = None
    for pid in candidates:
        try:
            p = patient_service.get_patient(db, pid)
        except patient_service.NotFound:
            continue
        if p.date_of_birth == clean["date_of_birth"]:
            match = p
            break
    if not match:
        _event(session, "use_existing_record", False, "dob mismatch")
        db.commit()
        # Never reveal which detail was wrong — this is identity verification.
        return {"verified": False, "message": "I couldn't verify that record. Offer to continue as a new registration instead."}

    existing = {f: _serialise(getattr(match, f)) for f in ALL_FIELDS if getattr(match, f) is not None}
    collected = dict(session.draft or {})
    session.draft = {**existing, **collected}  # what the caller said on this call wins
    session.mode, session.target_patient_id = "update", match.patient_id
    session.draft_revision += 1
    session.stage = "optional_offer" if not _missing_required(session.draft) else "collecting"
    _event(session, "use_existing_record", True, f"verified patient {match.patient_id}")
    db.commit()
    return {
        "verified": True,
        "current_record": build_readback(session.draft),
        "next_step": "Ask what they'd like to change. Save each change with update_patient_info, then call review_registration.",
    }


def review_registration(db: Session, session: CallSession, args: dict[str, Any] | None = None) -> dict:
    draft = session.draft or {}
    missing = _missing_required(draft)
    if missing:
        return {"ready": False, "missing_required_fields": [FIELD_LABELS[f] for f in missing],
                "next_step": "Collect the missing fields first."}
    session.reviewed_revision = session.draft_revision
    session.stage = "reviewing"
    _event(session, "review_registration", True, f"revision={session.draft_revision}")
    db.commit()
    return {
        "ready": True,
        "readback": build_readback(draft),
        "next_step": ("Read this back naturally in two or three short chunks, then ask if everything is correct. "
                      "Only if the caller clearly confirms, call submit_registration. If they correct anything, "
                      "call update_patient_info, then review_registration again."),
    }


def submit_registration(db: Session, session: CallSession, args: dict[str, Any] | None = None) -> dict:
    args = args or {}
    if not args.get("caller_confirmed", True):
        return {"success": False, "message": "Do not submit until the caller explicitly confirms the read-back."}
    draft = dict(session.draft or {})
    missing = _missing_required(draft)
    if missing:
        return {"success": False, "message": f"Still missing: {', '.join(FIELD_LABELS[f] for f in missing)}."}
    if session.reviewed_revision != session.draft_revision:
        return {"success": False, "message": "The information changed after the last read-back. Call review_registration and confirm again before saving."}

    # Idempotency: a retried webhook for an already-saved revision is a no-op.
    if session.saved_revision == session.draft_revision and session.patient_id:
        return {"success": True, "already_saved": True, "first_name": draft.get("first_name"), "patient_id": str(session.patient_id)}

    payload, errors = validate_fields(draft, partial=False)
    if errors:  # defence in depth; should be unreachable
        return {"success": False, "invalid_fields": errors}

    started = time.perf_counter()
    last_error = ""
    for attempt in range(1, SAVE_ATTEMPTS + 1):
        try:
            if session.mode == "update" and session.target_patient_id:
                patient = patient_service.update_patient(db, session.target_patient_id, payload)
                outcome = "updated"
            else:
                patient = patient_service.create_patient(db, payload, source="voice")
                outcome = "registered"
            break
        except (SQLAlchemyError, patient_service.NotFound) as exc:
            db.rollback()
            last_error = type(exc).__name__
            log.error("registration.save_failed", extra={"call_id": session.id, "attempt": attempt, "error": last_error})
    else:
        session.outcome = "failed"
        _event(session, "submit_registration", False, f"database write failed: {last_error}")
        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()
        return {"success": False, "message": "The record could not be saved because of a system error. Apologize, tell the caller it was NOT saved, and offer to try once more or to call back later. Never say it was saved."}

    ms = round((time.perf_counter() - started) * 1000, 1)
    session.patient_id = patient.patient_id
    session.saved_revision = session.draft_revision
    session.target_patient_id = patient.patient_id
    session.mode = "update"  # further corrections update this same record
    session.outcome = outcome
    session.stage = "saved"
    _event(session, "submit_registration", True, f"{outcome} patient {patient.patient_id}", ms)
    db.commit()

    # Observability requirement: log the final collected payload. Safe ONLY because
    # the demo uses fictional data; `LOG_FULL_PAYLOADS=false` redacts it.
    settings = get_settings()
    logged = {k: _serialise(v) for k, v in payload.items()} if settings.log_full_payloads else {"fields": sorted(payload)}
    log.info("registration.final_payload", extra={"call_id": session.id, "outcome": outcome,
                                                     "patient_id": str(patient.patient_id), "payload": logged, "db_ms": ms})
    return {
        "success": True,
        "outcome": outcome,
        "first_name": patient.first_name,
        "patient_id": str(patient.patient_id),
        "next_step": (f"Tell them: 'You're all set, {patient.first_name}.' Then offer to schedule a first appointment. "
                      "If they decline, thank them and end the call."),
    }


def restart_registration(db: Session, session: CallSession, args: dict[str, Any] | None = None) -> dict:
    if session.patient_id:
        # Already saved: keep the saved record, just reset the working copy.
        return {"restarted": False, "message": "This registration was already saved. Offer to update details instead."}
    session.draft = {}
    session.draft_revision += 1
    session.reviewed_revision = None
    session.mode, session.target_patient_id = "create", None
    session.duplicate_candidate_ids = []
    session.stage = "collecting"
    _event(session, "restart_registration", True, "draft cleared")
    db.commit()
    return {"restarted": True, "next_step": "Say no problem, we'll start fresh, and ask for their first and last name."}


def get_appointment_slots(db: Session, session: CallSession, args: dict[str, Any] | None = None) -> dict:
    args = args or {}
    slots = appt_service.available_slots(db, preference=args.get("preference"))
    session.stage = "scheduling"
    db.commit()
    return {"slots": [{"slot_id": s["slot_id"], "say": s["spoken"]} for s in slots],
            "next_step": "Offer two or three of these naturally (these are demo availability times). Book with book_appointment using the slot_id."}


def book_appointment(db: Session, session: CallSession, args: dict[str, Any]) -> dict:
    if not session.patient_id:
        return {"booked": False, "message": "Finish and save the registration before booking an appointment."}
    try:
        appt = appt_service.book(db, patient_id=session.patient_id, slot_id=str(args.get("slot_id", "")),
                                 reason=args.get("reason"), call_id=session.id)
    except appt_service.SlotUnavailable as exc:
        alternatives = appt_service.available_slots(db, limit=3)
        return {"booked": False, "message": str(exc), "alternatives": [{"slot_id": s["slot_id"], "say": s["spoken"]} for s in alternatives]}
    _event(session, "book_appointment", True, f"appointment {appt.id}")
    db.commit()
    return {"booked": True, "confirmation": f"{appt_service.spoken_time(appt.slot_start)} with {appt.provider_name.split(',')[0]}",
            "next_step": "Confirm the appointment time, ask if there's anything else, then say goodbye and end the call."}


TOOLS = {
    "update_patient_info": update_patient_info,
    "use_existing_record": use_existing_record,
    "review_registration": review_registration,
    "submit_registration": submit_registration,
    "restart_registration": restart_registration,
    "get_appointment_slots": get_appointment_slots,
    "book_appointment": book_appointment,
}


def run_tool(db: Session, call_id: str, name: str, args: dict[str, Any], *, caller_number: str | None = None, channel: str | None = None) -> dict:
    session = get_or_create_session(db, call_id, caller_number=caller_number, channel=channel)
    handler = TOOLS.get(name)
    if handler is None:
        return {"error": f"Unknown tool {name}"}
    started = time.perf_counter()
    try:
        result = handler(db, session, dict(args or {}))
    except SQLAlchemyError:
        db.rollback()
        log.exception("tool.db_error", extra={"call_id": call_id, "tool": name})
        result = {"error": "A temporary system problem occurred. Apologize briefly and try once more; never claim anything was saved."}
    log.info("tool.executed", extra={"call_id": call_id, "tool": name, "ms": round((time.perf_counter() - started) * 1000, 1),
                                     "ok": "error" not in result and result.get("success", True) is not False})
    return result
