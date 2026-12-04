# Implementation status

_Last updated: 2026-12-05_

| Area | State | Verification |
|---|---|---|
| Backend API (FastAPI) | Complete | 29/29 pytest passing; live smoke tests against production (401, 400, 404, 422, CRUD) |
| Validation layer | Complete | Parametrized tests for every field type |
| Voice registration engine | Complete | Simulated full calls in `tests/test_voice_flow.py` (happy path, corrections, invalid input, restart, dropped call, DB failure, returning caller, Spanish, double-booking) |
| Vapi assistant + number provisioning | Script complete | **Not yet run** — requires the account owner's Vapi private key |
| Postgres schema + RLS | Applied to Supabase | Live `/health` reports `database: ok` |
| Dashboard | Complete | Type-check and lint clean; deployed; login gate verified |
| Production webhook end-to-end | Verified | `scripts/live_e2e.py` replays a full Vapi call against the deployed API: 14/14 checks pass (spelled name, invalid phone re-prompt, read-back lock, correction, idempotent save, REST read-back, appointment, call record). Tool latency ≈ 300 ms. Test rows removed afterwards. |
| Real phone call end-to-end | **Not yet tested** | Blocked on Vapi provisioning |

Nothing in this repository claims a result that was not observed. The voice flow has been verified with automated simulations of Vapi's tool-call webhooks; a live phone test happens once the number is provisioned.
