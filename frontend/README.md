# CareIntake AI — Dashboard

Next.js 15 (App Router) · React 19 · Tailwind v4 · Recharts · Framer Motion · Vapi Web SDK.

```bash
cp .env.example .env.local   # point BACKEND_URL at the API
npm install && npm run dev
```

All data calls go through `app/api/backend/[...path]` — a server-side proxy that injects the API key, so no secret reaches the browser. `middleware.ts` gates every page behind the reviewer passcode when `DASHBOARD_PASSWORD` is set. See the root README for architecture.
