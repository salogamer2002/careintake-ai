# Deployment status

| Component | Host | URL | Status |
|---|---|---|---|
| REST API | Vercel (Python) | https://careintake-api.vercel.app | ✅ Live — `/health` OK, DB connected |
| API docs | Vercel | https://careintake-api.vercel.app/docs | ✅ Live |
| Dashboard | Vercel (Next.js) | https://careintake-dashboard.vercel.app | ✅ Live — passcode-protected |
| Database | Supabase (us-east-1, PG 17) | transaction pooler | ✅ Live — RLS on, least-privilege app role |
| Voice assistant | Vapi | — | 🟡 Pending: run `scripts/provision_vapi.py` with the Vapi private key |
| Phone number | Vapi (free U.S. number) | — | 🟡 Pending provisioning |

## To finish the voice layer
```bash
export VAPI_API_KEY=<vapi private key>
export BACKEND_URL=https://careintake-api.vercel.app
export VAPI_WEBHOOK_SECRET=<same value as the API env var>
python scripts/provision_vapi.py --area-code 415
```
Then set `PUBLIC_PHONE_NUMBER`, `VAPI_ASSISTANT_ID` and `VAPI_PUBLIC_KEY` on the API project and redeploy.

## Cost
All components run on free tiers. Vapi's trial credit covers roughly 60–80 minutes of calls. No billing has been enabled anywhere.
