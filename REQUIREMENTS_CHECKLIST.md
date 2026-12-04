# Requirements checklist (traceability)

Legend: ✅ done & verified · 🟡 done, awaiting external step · ⬜ not done

## Voice agent
| Requirement | Status | Where |
|---|---|---|
| Real, dialable U.S. phone number | ✅ | +1 (469) 570-7020, provisioned by `scripts/provision_vapi.py` |
| Natural, LLM-powered conversation | ✅ | `backend/app/prompts/ava_system_prompt.md`, ElevenLabs + Deepgram config |
| Collect all required demographics | ✅ | `services/registration.py`, `services/validation.py` |
| Optional fields offered once | ✅ | prompt + `optional_offer` stage |
| Validate & re-prompt the specific invalid field | ✅ | `update_patient_info` → `invalid_fields`; test `test_invalid_values_are_reprompted_specifically` |
| Read back and confirm before saving | ✅ | revision-locked `review_registration` / `submit_registration`; tests |
| Corrections during read-back | ✅ | test `test_happy_path_with_correction_and_idempotent_save` |
| "You're all set, [First Name]" + end call | ✅ | submit result `next_step` + `endCall` tool |
| Start over | ✅ | `restart_registration`; test |
| Uses the same service layer as the API | ✅ | `services/patients.py` |
| Log final payload | ✅ | `registration.final_payload` structured log |

## Data & API
| Requirement | Status | Where |
|---|---|---|
| Persistent database | ✅ | Supabase Postgres (verified live: `/health` → `database: ok`) |
| GET/POST `/patients` with filters | ✅ | `api/routes.py` |
| GET/PUT/DELETE `/patients/:id` (soft delete) | ✅ | verified live |
| 200/201/400/404/422/500 + envelope | ✅ | `main.py` exception handlers; verified live |
| Server-side validation | ✅ | Pydantic → shared validators |
| No hard-coded secrets | ✅ | secret scan before commit; env vars only |

## Bonus
| Feature | Status |
|---|---|
| Duplicate detection (exact phrasing from brief) | ✅ |
| Appointment scheduling | ✅ |
| Spanish support | ✅ |
| Call transcripts + AI summaries | ✅ |
| Dashboard | ✅ https://careintake-dashboard.vercel.app |
| Automated tests | ✅ 29 passing |

## Deliverables
| Item | Status |
|---|---|
| GitHub repository | ✅ https://github.com/salogamer2002/careintake-ai |
| README (setup, architecture, stack rationale, env vars, limitations, next steps) | ✅ |
| Phone number | ✅ +1 (469) 570-7020 |
| API base URL | ✅ https://careintake-api.vercel.app |
