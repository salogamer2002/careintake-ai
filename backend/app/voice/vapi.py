"""Vapi server-webhook adapter.

This is the ONLY module that knows Vapi's payload shapes. It translates Vapi
messages into calls on the provider-agnostic registration service, so moving
to Retell / ElevenLabs Agents / raw Twilio means rewriting this file only.

Handled message types
  tool-calls          -> run registration tools, return {"results": [...]}
  status-update       -> call lifecycle (in-progress / ended)
  conversation-update -> live transcript for the dashboard
  end-of-call-report  -> final transcript, summary, duration, ended reason
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db import SessionLocal, get_db
from app.models import CallSession, utcnow
from app.services import registration

router = APIRouter(prefix="/webhooks", tags=["voice"])
log = get_logger("vapi")


def verify_vapi_secret(
    x_vapi_secret: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    expected = get_settings().vapi_webhook_secret
    if not expected:
        return
    bearer = authorization.removeprefix("Bearer ").strip() if authorization else None
    if expected not in (x_vapi_secret, bearer):
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


def _call_meta(message: dict) -> tuple[str | None, str | None, str]:
    call = message.get("call") or {}
    call_id = call.get("id")
    number = (call.get("customer") or {}).get("number")
    channel = "web" if call.get("type") == "webCall" else "phone"
    return call_id, number, channel


def _parse_args(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}
    return {}


def _transcript(items: list[dict]) -> list[dict]:
    out = []
    for m in items or []:
        role = m.get("role")
        text = m.get("message") if isinstance(m.get("message"), str) else m.get("content")
        if role in ("user", "bot", "assistant") and isinstance(text, str) and text.strip():
            out.append({"role": "caller" if role == "user" else "agent", "text": text.strip(),
                        "t": m.get("secondsFromStart")})
    return out


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


@router.post("/vapi", dependencies=[Depends(verify_vapi_secret)])
async def vapi_webhook(request: Request, background: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    body = await request.json()
    message = body.get("message") or {}
    mtype = message.get("type")
    call_id, number, channel = _call_meta(message)

    if mtype == "tool-calls":
        results = []
        calls = message.get("toolCallList") or [t.get("toolCall") for t in message.get("toolWithToolCallList") or []]
        for tc in calls or []:
            if not tc:
                continue
            fn = tc.get("function") or {}
            name, args = fn.get("name"), _parse_args(fn.get("arguments"))
            result = registration.run_tool(db, call_id or "unknown-call", name, args, caller_number=number, channel=channel)
            results.append({"toolCallId": tc.get("id"), "name": name, "result": json.dumps(result, default=str)})
        return {"results": results}

    if not call_id:
        return {"ok": True}

    if mtype == "status-update":
        session = registration.get_or_create_session(db, call_id, caller_number=number, channel=channel)
        if message.get("status") == "ended" and session.status != "ended":
            session.status = "ended"
            session.ended_at = session.ended_at or utcnow()
        db.commit()
        log.info("call.status", extra={"call_id": call_id, "status": message.get("status")})
        return {"ok": True}

    if mtype == "conversation-update":
        session = registration.get_or_create_session(db, call_id, caller_number=number, channel=channel)
        session.transcript = _transcript(message.get("messages") or [])
        db.commit()
        return {"ok": True}

    if mtype == "end-of-call-report":
        session = registration.get_or_create_session(db, call_id, caller_number=number, channel=channel)
        artifact = message.get("artifact") or {}
        transcript = _transcript(artifact.get("messages") or message.get("messages") or [])
        if transcript:
            session.transcript = transcript
        started, ended = _parse_ts(message.get("startedAt")), _parse_ts(message.get("endedAt"))
        if started:
            session.started_at = started
        session.ended_at = ended or utcnow()
        session.duration_seconds = message.get("durationSeconds") or (
            (session.ended_at - session.started_at).total_seconds() if started else None)
        session.ended_reason = str(message.get("endedReason") or "")[:80] or None
        session.status = "ended"
        if session.outcome == "in_progress":
            # Dropped / abandoned before confirmation: nothing was saved, by design.
            session.outcome = "incomplete"
        session.summary = (message.get("analysis") or {}).get("summary") or session.summary
        db.commit()
        log.info("call.ended", extra={
            "call_id": call_id, "outcome": session.outcome, "ended_reason": session.ended_reason,
            "duration_s": session.duration_seconds, "patient_id": str(session.patient_id) if session.patient_id else None,
            "final_draft": session.draft if get_settings().log_full_payloads else sorted((session.draft or {}).keys()),
        })
        if get_settings().groq_api_key and session.transcript:
            background.add_task(summarise_with_groq, call_id)
        return {"ok": True}

    return {"ok": True}


def summarise_with_groq(call_id: str) -> None:
    """Best-effort post-call summary using Groq (fast + free tier). Never blocks a call."""
    settings = get_settings()
    db = SessionLocal()
    try:
        session = db.get(CallSession, call_id)
        if not session:
            return
        convo = "\n".join(f"{m['role']}: {m['text']}" for m in session.transcript[-80:])
        resp = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json={
                "model": settings.groq_model,
                "temperature": 0.2,
                "max_tokens": 160,
                "messages": [
                    {"role": "system", "content": "Summarize this patient-registration phone call for clinic staff in 2 short sentences: outcome, notable corrections or issues, and any appointment booked. No preamble."},
                    {"role": "user", "content": f"Outcome: {session.outcome}\n\n{convo}"},
                ],
            },
            timeout=10,
        )
        resp.raise_for_status()
        session.summary = resp.json()["choices"][0]["message"]["content"].strip()
        db.commit()
    except Exception as exc:  # noqa: BLE001 — summaries are optional
        log.warning("summary.failed", extra={"call_id": call_id, "error": type(exc).__name__})
    finally:
        db.close()
