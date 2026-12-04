"""Mock appointment scheduling (assessment bonus).

Availability is generated deterministically (next 5 business days, fixed
times, two demo providers). Bookings are real rows; a UNIQUE constraint on
(provider, slot_start) guarantees no double booking even under concurrency.
"""
from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Appointment

PROVIDERS = ("Dr. Maya Patel, Family Medicine", "Dr. James Chen, Internal Medicine")
TIMES = (time(9, 0), time(10, 30), time(13, 0), time(14, 30), time(16, 0))


class SlotUnavailable(Exception):
    pass


def _tz() -> ZoneInfo:
    return ZoneInfo(get_settings().clinic_timezone)


def _slot_id(start: datetime, provider_idx: int) -> str:
    return f"{start.strftime('%Y%m%d%H%M')}-{provider_idx}"


def parse_slot_id(slot_id: str) -> tuple[datetime, str]:
    try:
        stamp, idx = slot_id.strip().split("-")
        start = datetime.strptime(stamp, "%Y%m%d%H%M").replace(tzinfo=_tz())
        return start, PROVIDERS[int(idx)]
    except (ValueError, IndexError):
        raise SlotUnavailable("Unknown slot id") from None


def to_local(dt: datetime) -> datetime:
    # SQLite returns naive wall-clock values; Postgres returns aware UTC values.
    return dt.replace(tzinfo=_tz()) if dt.tzinfo is None else dt.astimezone(_tz())


def spoken_time(start: datetime) -> str:
    local = to_local(start)
    hour = local.strftime("%I").lstrip("0")
    minute = "" if local.minute == 0 else local.strftime(":%M")
    return f"{local.strftime('%A, %B')} {local.day} at {hour}{minute} {local.strftime('%p')}"


def available_slots(db: Session, *, preference: str | None = None, limit: int = 4) -> list[dict]:
    now = datetime.now(_tz())
    booked = {
        (a.provider_name, to_local(a.slot_start).replace(tzinfo=None))
        for a in db.scalars(select(Appointment).where(Appointment.status == "booked"))
    }
    pref = (preference or "").lower()
    slots: list[dict] = []
    day = now.date()
    while len(slots) < 40 and day < now.date() + timedelta(days=14):
        day += timedelta(days=1)
        if day.weekday() >= 5:
            continue
        if any(d in pref for d in ("monday", "tuesday", "wednesday", "thursday", "friday")) and day.strftime("%A").lower() not in pref:
            continue
        for t in TIMES:
            if "morning" in pref and t.hour >= 12:
                continue
            if "afternoon" in pref and t.hour < 12:
                continue
            for idx, provider in enumerate(PROVIDERS):
                start = datetime.combine(day, t, tzinfo=_tz())
                if (provider, start.replace(tzinfo=None)) in booked:
                    continue
                slots.append({
                    "slot_id": _slot_id(start, idx),
                    "start": start.isoformat(),
                    "provider": provider,
                    "spoken": f"{spoken_time(start)} with {provider.split(',')[0]}",
                })
    # Spread suggestions across days/providers rather than four back-to-back times.
    picked, seen_days = [], set()
    for s in slots:
        key = s["start"][:10]
        if key not in seen_days:
            picked.append(s)
            seen_days.add(key)
        if len(picked) >= limit:
            break
    return picked or slots[:limit]


def book(db: Session, *, patient_id: uuid.UUID, slot_id: str, reason: str | None, call_id: str | None) -> Appointment:
    start, provider = parse_slot_id(slot_id)
    if start <= datetime.now(_tz()):
        raise SlotUnavailable("That time has already passed")
    appt = Appointment(
        patient_id=patient_id, provider_name=provider, slot_start=start,
        reason=(reason or "New patient visit")[:200], call_id=call_id,
    )
    db.add(appt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise SlotUnavailable("That slot was just taken") from None
    db.refresh(appt)
    return appt
