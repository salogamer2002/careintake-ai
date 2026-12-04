#!/usr/bin/env python3
"""Provision (or update) the Ava voice agent and a free U.S. phone number on Vapi.

Infrastructure-as-code for the voice layer: the assistant config, prompt and
tool schemas live in git, and this script makes Vapi match them. Re-running is
safe: it PATCHes the existing assistant and reuses the existing number.

Usage:
  export VAPI_API_KEY=...            # Vapi *private* key (dashboard → API Keys)
  export BACKEND_URL=https://<your-api-host>
  export VAPI_WEBHOOK_SECRET=...     # same value configured on the backend
  python scripts/provision_vapi.py [--area-code 469]

Optional env:
  LLM_PROVIDER / LLM_MODEL   default openai / gpt-4.1 (e.g. groq / llama-3.3-70b-versatile)
  VOICE_ID                   ElevenLabs voice id (default: Sarah)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "scripts" / ".vapi-state.json"
API = "https://api.vapi.ai"

S = {"type": "string"}


def tool(name: str, description: str, properties: dict | None = None, required: list[str] | None = None, speak: str | None = None) -> dict:
    t = {
        "type": "function",
        "async": False,
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": required or []},
        },
    }
    if speak:  # short filler so the caller never sits in silence during a save
        t["messages"] = [{"type": "request-start", "content": speak, "blocking": False}]
    return t


FIELD_PROPS = {
    "first_name": {**S, "description": "Patient first name"},
    "last_name": {**S, "description": "Patient last name. If spelled out letter by letter, join the letters (D-A-V-I-S -> Davis)."},
    "date_of_birth": {**S, "description": "Date of birth as MM/DD/YYYY"},
    "sex": {**S, "enum": ["Male", "Female", "Other", "Decline to Answer"]},
    "phone_number": {**S, "description": "U.S. phone number, digits only"},
    "address_line_1": {**S, "description": "Street address, e.g. 123 Main Street"},
    "address_line_2": {**S, "description": "Apartment, suite or unit"},
    "city": S,
    "state": {**S, "description": "U.S. state name or 2-letter abbreviation"},
    "zip_code": {**S, "description": "5-digit ZIP or ZIP+4"},
    "email": {**S, "description": "Email address, e.g. jane.doe@example.com"},
    "insurance_provider": {**S, "description": "Insurance company name"},
    "insurance_member_id": {**S, "description": "Insurance member/subscriber ID (letters and numbers)"},
    "preferred_language": {**S, "description": "Preferred language for care, e.g. English or Spanish"},
    "emergency_contact_name": {**S, "description": "Emergency contact full name"},
    "emergency_contact_phone": {**S, "description": "Emergency contact U.S. phone number, digits only"},
    "conversation_language": {**S, "enum": ["English", "Spanish"], "description": "Language the call is being conducted in"},
}

TOOLS = [
    tool("update_patient_info",
         "Call this IMMEDIATELY after every caller answer that contains any detail — even a one-word answer like 'Male' — before you reply. "
         "Pass only fields the caller actually said, exactly as heard (never pad or fix a phone number yourself). "
         "Returns which fields were saved, which were invalid (re-ask those), what is still missing, and duplicate-record hints.",
         FIELD_PROPS),
    tool("use_existing_record",
         "Caller wants to update an existing record found by phone number. Verifies identity by date of birth.",
         {"date_of_birth": {**S, "description": "Date of birth as MM/DD/YYYY"}}, ["date_of_birth"]),
    tool("review_registration",
         "Get the read-back of everything collected. Must be read to the caller and confirmed before saving."),
    tool("submit_registration",
         "Save the registration. Call ONLY after the caller explicitly confirmed the latest read-back.",
         {"caller_confirmed": {"type": "boolean", "description": "True only if the caller clearly said the read-back is correct"}},
         ["caller_confirmed"]),
    tool("restart_registration", "Caller wants to start over. Clears all collected details."),
    tool("get_appointment_slots", "Get available first-appointment times (demo availability).",
         {"preference": {**S, "description": "Optional preference such as morning, afternoon, or a weekday"}}),
    tool("book_appointment", "Book the chosen appointment slot for the just-registered patient.",
         {"slot_id": {**S, "description": "slot_id from get_appointment_slots"},
          "reason": {**S, "description": "Optional short visit reason"}}, ["slot_id"]),
    {"type": "endCall"},
]


def load_prompt() -> str:
    text = (ROOT / "backend" / "app" / "prompts" / "ava_system_prompt.md").read_text()
    return re.sub(r"<!--.*?-->\n?", "", text, flags=re.S).strip()


def assistant_config(backend_url: str, secret: str | None) -> dict:
    provider = os.getenv("LLM_PROVIDER", "openai")
    model = os.getenv("LLM_MODEL", "gpt-4.1")
    server = {"url": f"{backend_url.rstrip('/')}/webhooks/vapi", "timeoutSeconds": 20}
    if secret:
        server["headers"] = {"x-vapi-secret": secret}
    return {
        "name": "Ava - CareIntake Registration",
        "firstMessage": (
            "Hi, thanks for calling CareIntake! I'm Ava, and I'll get you registered in a few minutes. "
            "Made-up details are fine on this demo line. What's your first and last name?"
        ),
        "firstMessageMode": "assistant-speaks-first",
        "model": {
            "provider": provider,
            "model": model,
            "temperature": 0.3,
            "maxTokens": 300,
            "messages": [{"role": "system", "content": load_prompt()}],
            "tools": TOOLS,
        },
        "voice": {
            "provider": "11labs",
            "voiceId": os.getenv("VOICE_ID", "EXAVITQu4vr4xnSDxMaL"),
            "model": "eleven_flash_v2_5",  # lowest-latency multilingual ElevenLabs model (EN + ES)
            # Tuned for narrow-band phone lines (8 kHz, often re-compressed on international routes):
            # a steadier voice with no style exaggeration survives codecs without sounding warbly/robotic.
            "stability": 0.6,
            "similarityBoost": 0.75,
            "style": 0.0,
            "useSpeakerBoost": True,
            "optimizeStreamingLatency": 2,  # keeps full text normalisation and quality; flash is already ~75 ms
            # Synthesise whole phrases/sentences: fewer, longer chunks = continuous natural prosody,
            # no audible seams between tiny fragments (12-char chunks sounded choppy).
            "chunkPlan": {"enabled": True, "minCharacters": 30, "punctuationBoundaries": [".", "!", "?", ";", ":"]},
        },
        "transcriber": {
            "provider": "deepgram",
            "model": "nova-3",
            "language": os.getenv("STT_LANGUAGE", "multi"),  # English + Spanish code-switching
            "smartFormat": True,
            "keyterm": ["CareIntake", "Ava"],  # Nova-3 keyterm prompting: fewer mis-hearings of the brand/agent name
        },
        "server": server,
        "serverMessages": ["tool-calls", "status-update", "conversation-update", "end-of-call-report"],
        "endCallMessage": "Thanks for calling, take care!",
        "voicemailMessage": "Hi, this is Ava from CareIntake. Please call us back when you have a moment to register.",
        "maxDurationSeconds": 480,  # 8 min: a full registration + appointment fits; protects the limited trial credit
        "silenceTimeoutSeconds": 30,  # idle prompts at 14 s and 28 s, then hang up
        "backgroundDenoisingEnabled": True,
        "backgroundSound": "off",  # Vapi's default phone ambience ("office") turns to mush on compressed lines
        "backgroundDenoisingEnabled": True,  # cleaner caller audio from noisy mobiles → better transcription
        "startSpeakingPlan": {"waitSeconds": 0.4, "smartEndpointingPlan": {"provider": "livekit"},
                              # end-of-turn fallback when the transcript has no final punctuation (default 1.5 s felt laggy)
                              "transcriptionEndpointingPlan": {"onPunctuationSeconds": 0.1, "onNoPunctuationSeconds": 1.0, "onNumberSeconds": 0.5}},
        "stopSpeakingPlan": {"numWords": 2, "voiceSeconds": 0.2, "backoffSeconds": 1},
        "messagePlan": {"idleMessages": ["Are you still there?", "Take your time, I'm here whenever you're ready."],
                        "idleTimeoutSeconds": 14, "idleMessageMaxSpokenCount": 2},
        "analysisPlan": {"summaryPlan": {"enabled": True}},
        "metadata": {"app": "careintake-ai"},
    }


def die(resp: httpx.Response, what: str) -> None:
    print(f"✗ {what} failed: HTTP {resp.status_code}\n{resp.text}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--area-code", default=os.getenv("AREA_CODE", ""))
    ap.add_argument("--skip-number", action="store_true")
    args = ap.parse_args()

    key, backend = os.getenv("VAPI_API_KEY"), os.getenv("BACKEND_URL")
    if not key or not backend:
        sys.exit("Set VAPI_API_KEY and BACKEND_URL first.")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    h = {"Authorization": f"Bearer {key}"}
    cfg = assistant_config(backend, os.getenv("VAPI_WEBHOOK_SECRET"))

    with httpx.Client(base_url=API, headers=h, timeout=30) as c:
        aid = state.get("assistant_id")
        if aid:
            r = c.patch(f"/assistant/{aid}", json=cfg)
            if r.status_code == 404:
                aid = None
            elif r.status_code >= 400:
                die(r, "update assistant")
        if not aid:
            r = c.post("/assistant", json=cfg)
            if r.status_code >= 400:
                die(r, "create assistant")
            aid = r.json()["id"]
        state["assistant_id"] = aid
        print(f"✓ assistant {aid}")
        STATE.write_text(json.dumps(state, indent=2))  # persist before the number step can fail

        if not args.skip_number:
            number = state.get("phone_number")
            pid = state.get("phone_number_id")
            if pid:
                r = c.patch(f"/phone-number/{pid}", json={"assistantId": aid})
                if r.status_code >= 400:
                    pid = None
            if not pid:
                body = {"provider": "vapi", "assistantId": aid, "name": "CareIntake Ava"}
                if args.area_code:
                    body["numberDesiredAreaCode"] = args.area_code
                r = c.post("/phone-number", json=body)
                if r.status_code >= 400:
                    die(r, "provision phone number")
                data = r.json()
                pid, number = data["id"], data.get("number")
            state.update(phone_number_id=pid, phone_number=number)
            print(f"✓ phone number {number}  (id {pid})")

    STATE.write_text(json.dumps(state, indent=2))
    print("\nSet these on the backend + dashboard:")
    print(f"  VAPI_ASSISTANT_ID={aid}")
    if state.get("phone_number"):
        print(f"  PUBLIC_PHONE_NUMBER={state['phone_number']}")


if __name__ == "__main__":
    main()
