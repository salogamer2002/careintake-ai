# Implementation status

_Last updated: 2026-12-05_

| Area | State | Verification |
|---|---|---|
| Backend API (FastAPI) | Complete | 34/34 pytest passing; live smoke tests against production (401, 400, 404, 422, CRUD) |
| Validation layer | Complete | Parametrized tests for every field type |
| Voice registration engine | Complete | Simulated full calls in `tests/test_voice_flow.py` (happy path, corrections, invalid input, restart, dropped call, DB failure, returning caller, Spanish, double-booking) |
| Vapi assistant + number provisioning | Complete | Assistant and +1 (469) 570-7020 created; configuration read back from Vapi API and verified |
| Postgres schema + RLS | Applied to Supabase | Live `/health` reports `database: ok` |
| Dashboard | Complete | Type-check and lint clean; deployed; login gate verified |
| Production webhook end-to-end | Verified | `scripts/live_e2e.py` replays a full Vapi call against the deployed API: 14/14 checks pass (spelled name, invalid phone re-prompt, read-back lock, correction, idempotent save, REST read-back, appointment, call record). Tool latency ≈ 300 ms. Test rows removed afterwards. |
| Real voice call end-to-end | Verified | `scripts/voice_e2e.py` holds a real spoken conversation with Ava over Vapi's websocket transport (same STT → LLM → TTS pipeline as the phone line): name, DOB, sex, a deliberately 9-digit phone number (re-prompted immediately), address, ZIP correction after read-back, confirmed save, appointment booked, Ava hangs up. Vapi-measured turn latency ≈ 1.8–2.2 s; TTS stream had 0 late audio chunks. A full registration plus appointment was also completed over a real inbound phone call to +1 (469) 570-7020 (median turn latency ≈ 2.1 s). |
| Database keep-alive | Verified | Daily Vercel cron (06:17 UTC) calls `/health`, which reads the `patients` table, so the free Supabase project isn't paused for inactivity. The cron is registered on the production deployment. |
| Known limit: international callers | Documented | Calls from outside the US (e.g. Pakistani mobile networks) reach Ava, but the carrier's international route compresses audio; use the browser call for HD audio. |

Nothing in this repository claims a result that was not observed. The voice flow is verified both by simulated tool-call webhooks and by real spoken test calls; test records are deleted after each run.
