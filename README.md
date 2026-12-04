# CareIntake AI — Voice Patient Registration

> **Independent technical demo** built for the CareCloud AI Engineer assessment. It is **not** an official CareCloud product, uses **fictional data only**, and is **not** HIPAA-certified.

A caller dials a U.S. number and talks to **Ava**, a natural-sounding AI intake coordinator. Ava collects patient demographics conversationally, validates every field on the server, reads everything back, saves only after the caller confirms, and says *"You're all set, [First Name]."* Every record is also available through a REST API and a live operations dashboard.

| | |
|---|---|
| **Phone number** | **+1 (469) 570-7020** — call and talk to Ava (please use made-up details) |
| **REST API** | https://careintake-api.vercel.app · interactive docs at [`/docs`](https://careintake-api.vercel.app/docs) |
| **Dashboard** | https://careintake-dashboard.vercel.app (passcode in the submission email) |

---

## Architecture

```mermaid
flowchart LR
    Caller((Caller)) -- PSTN --> Vapi
    Browser((Browser demo)) -- WebRTC --> Vapi
    subgraph Vapi [Vapi voice runtime]
      STT[Deepgram Nova-3<br/>multilingual] --> LLM[LLM + function calling] --> TTS[ElevenLabs Flash v2.5]
    end
    LLM -- "tool calls (x-vapi-secret)" --> API
    subgraph API [FastAPI · Vercel]
      WH[/webhooks/vapi/] --> REG[Registration state machine]
      REST[/REST /patients …/] --> SVC
      REG --> SVC[Patient service] --> VAL[Validation<br/>single source of truth]
    end
    SVC --> DB[(Supabase Postgres<br/>RLS · least-privilege role)]
    Dash[Next.js dashboard] -- server-side proxy + API key --> REST
    WH -. end-of-call .-> Groq[Groq Llama 3.3<br/>call summary]
```

**Key idea — the prompt owns tone, the backend owns truth.** The LLM decides *how* to talk; deterministic Python decides *what is valid* and *when saving is allowed*:

- `update_patient_info` validates each field the moment it is spoken and returns plain-English reasons for anything invalid ("I only heard 7 digits…"), so Ava re-asks **only** that field.
- `review_registration` produces the read-back and stamps a revision number. `submit_registration` refuses to save unless the caller confirmed **the latest** read-back — if anything changes after the read-back, the save is blocked until Ava reads it back again. This is enforced in code, not left to the prompt.
- Saves are idempotent (a retried tool call never creates two patients), retried once on a transient DB error, and a failure is reported honestly — Ava never claims a save that didn't happen.
- Corrections after saving update the same record; a returning caller's phone number triggers the duplicate-detection flow (verified by date of birth, without revealing the stored record).
- The voice agent, REST API and dashboard all write through the **same service layer and validators**.

### Lessons applied from an earlier prototype
A previous version re-confirmed details mid-call, read the summary back twice, and didn't recognise "register it" as a yes. This build fixes that structurally: tool results include an explicit `already_collected_do_not_ask_again` list, there is exactly one read-back per version of the data, and the prompt treats any clear affirmation as confirmation.

## Tech stack & why

| Layer | Choice | Why |
|---|---|---|
| Voice runtime | **Vapi** | Free U.S. numbers, low-latency streaming, barge-in, smart endpointing, web + phone with one config. Faster to production-quality than hand-rolling Twilio media streams. |
| STT | **Deepgram Nova-3** (`multi`) | Best-in-class phone-audio accuracy; English/Spanish code-switching. |
| TTS | **ElevenLabs Flash v2.5** | Most natural voice available at ~75 ms model latency; multilingual. |
| LLM | **GPT-4.1** via Vapi (configurable to Groq) | Reliable multi-tool function calling mid-conversation. Groq is used for post-call summaries; its free-tier token-per-minute limits make it a risky choice for the live turn loop. |
| API | **Python 3.12 · FastAPI · SQLAlchemy 2 · Pydantic v2** | Typed, fast, auto-generated OpenAPI docs. |
| Database | **Supabase PostgreSQL 17** | Persistent, managed, free; RLS enabled, app uses a role that **cannot hard-delete**. |
| Dashboard | **Next.js 15 · React 19 · Tailwind v4** | Live ops view: KPIs, transcripts, tool timeline, browser voice demo. |
| Hosting | **Vercel** (API + dashboard) | Free, zero-ops, HTTPS. |

## REST API

Auth: `X-API-Key` header on all data endpoints. Every response uses the envelope `{"data": …, "error": null}`.

| Method | Path | Notes |
|---|---|---|
| GET | `/patients` | Filters `last_name`, `date_of_birth`, `phone_number`, plus `q`, `limit`, `offset`, `sort` |
| GET | `/patients/{id}` | 404 if missing or soft-deleted |
| POST | `/patients` | 201; 422 with per-field `details`; 400 for malformed JSON |
| PUT | `/patients/{id}` | Partial update; validates only provided fields |
| DELETE | `/patients/{id}` | Soft delete (`deleted_at`) |
| GET | `/patients/{id}/calls` | Transcripts linked to a patient |
| GET | `/calls`, `/calls/{id}` | Voice sessions: transcript, draft, tool events, AI summary |
| GET/POST | `/appointments`, `/appointments/slots` | First-visit booking (409 on a taken slot) |
| GET | `/stats` | Database-derived dashboard metrics |
| GET | `/health` | Liveness + DB check (no auth) |

```bash
curl -s "https://careintake-api.vercel.app/patients?last_name=Doe" -H "X-API-Key: $API_KEY"
```

Status codes: 200, 201, 400, 401, 404, 409, 422, 500 (all in the same envelope).

## Running locally

```bash
# API
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env            # SQLite by default; set DATABASE_URL for Postgres
.venv/bin/uvicorn app.main:app --reload
.venv/bin/pytest -q             # 29 tests

# Dashboard
cd frontend && cp .env.example .env.local && npm install && npm run dev

# Voice agent (creates/updates the assistant and a free U.S. number)
export VAPI_API_KEY=... BACKEND_URL=https://<api-host> VAPI_WEBHOOK_SECRET=...
python scripts/provision_vapi.py --area-code 415
```

Postgres schema: `backend/migrations/001_init.sql` (CHECK constraints, partial indexes, RLS).

## Environment variables

**API** (`backend/.env.example`): `DATABASE_URL`, `API_KEY`, `VAPI_WEBHOOK_SECRET`, `CORS_ORIGINS`, `LOG_FULL_PAYLOADS`, `SEED_DEMO_DATA`, `PUBLIC_PHONE_NUMBER`, `VAPI_PUBLIC_KEY`, `VAPI_ASSISTANT_ID`, `GROQ_API_KEY`, `GROQ_MODEL`, `CLINIC_TIMEZONE`.
**Dashboard** (`frontend/.env.example`): `BACKEND_URL`, `BACKEND_API_KEY`, `DASHBOARD_PASSWORD`, `SESSION_SECRET`, `NEXT_PUBLIC_API_BASE_URL`.
**Provisioning**: `VAPI_API_KEY`, `BACKEND_URL`, `VAPI_WEBHOOK_SECRET`, optional `LLM_PROVIDER`, `LLM_MODEL`, `VOICE_ID`, `STT_LANGUAGE`.

No keys are committed; all secrets live in the hosting provider's environment settings.

## Bonus features
- Duplicate detection with the exact phrasing from the brief, verified by DOB
- Spanish conversations (auto-detected; preferred language recorded)
- First-appointment scheduling with double-booking prevention
- Stored transcripts, per-call tool timeline and Groq-generated call summaries
- Dashboard with live metrics, browser voice demo, patient CRUD, API explorer
- 29 automated tests (API contract + full voice flows, including dropped calls and DB failure)
- Final registration payload logged as structured JSON (`registration.final_payload`)

## Known limitations
- Demo-grade security: one shared API key and a reviewer passcode, not per-user auth/RBAC.
- Full payloads are logged for review — appropriate only because data is fictional. Real PHI would require redaction, a BAA-covered stack, audit logging and encryption controls.
- Appointment availability is mock data (two providers, fixed slots).
- Serverless cold starts can add ~1 s to the first webhook after idle; Vapi's filler phrase covers the save step.
- Free-tier limits: Vapi credit (~60–80 call-minutes). Supabase pauses free projects after 7 days without database activity, so a daily Vercel cron hits `/health`, which reads the `patients` table, and keeps the database awake.

## Next steps
1. Per-staff authentication (SSO) and role-based access; audit trail of every record change.
2. Address verification (USPS/Smarty) and insurance eligibility checks (X12 270/271).
3. Push registrations to an EHR via FHIR `Patient` resources.
4. SMS confirmation with a link to complete forms; outbound reminder calls.
5. Call-quality analytics: per-field re-ask rate, time-to-register, drop-off stage.
6. Automated voice regression tests (simulated callers) in CI.
