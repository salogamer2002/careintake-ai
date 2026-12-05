"use client";
import { useState } from "react";
import { BookOpen, Check, ClipboardCopy, Code2, FlaskConical, Play } from "lucide-react";
import { PageHeader } from "@/components/shell";
import { Badge, Button, Card, CardHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { cx } from "@/lib/format";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "https://<api-host>";
const SAMPLE = JSON.stringify({ first_name: "Maria", last_name: "Lopez", date_of_birth: "04/12/1991", sex: "Female", phone_number: "(512) 555-0142",
  address_line_1: "88 Congress Ave", city: "Austin", state: "TX", zip_code: "78701", email: "maria.lopez@example.com" }, null, 2);

type Ep = { m: "GET" | "POST" | "PUT" | "DELETE"; p: string; d: string; try?: string; body?: string };
const EPS: Ep[] = [
  { m: "GET", p: "/patients", d: "List active patients. Filters: last_name, date_of_birth, phone_number, q; limit/offset/sort.", try: "/patients?limit=3" },
  { m: "GET", p: "/patients/:id", d: "One patient by UUID (404 if missing or soft-deleted)." },
  { m: "POST", p: "/patients", d: "Create. Server-side validation → 422 with per-field details. Phone/state/ZIP normalised.", try: "/patients", body: SAMPLE },
  { m: "PUT", p: "/patients/:id", d: "Partial update — only the fields you send are validated and changed." },
  { m: "DELETE", p: "/patients/:id", d: "Soft delete: sets deleted_at; the record disappears from reads but is never destroyed." },
  { m: "GET", p: "/calls", d: "Voice sessions with transcript, live draft, tool events and AI summary.", try: "/calls?limit=2" },
  { m: "GET", p: "/appointments/slots", d: "Demo provider availability used by the agent.", try: "/appointments/slots" },
  { m: "GET", p: "/stats", d: "Database-derived dashboard metrics.", try: "/stats" },
  { m: "GET", p: "/health", d: "Liveness + database check (no auth).", try: "/health" },
];
const MC: Record<string, string> = { GET: "bg-ok-soft text-ok", POST: "bg-sky-soft text-sky-brand", PUT: "bg-violet-soft text-violet-brand", DELETE: "bg-bad-soft text-bad" };

const SCENARIOS = [
  ["Happy path", "Give your name, spell the last name, DOB, sex, phone, address. Decline extras. Confirm the read-back → “You're all set, [name].”"],
  ["Everything at once", "Say “I'm Jane Doe, born March 3rd 1990, female, 555-…” in one breath — Ava only asks for what's still missing."],
  ["Invalid input", "Give a 7-digit phone, a future birth date, or a 4-digit ZIP — Ava explains the specific problem and re-asks only that field."],
  ["Correction during read-back", "Say “actually my ZIP is 78702” — the draft updates and Ava reads back again before saving (enforced by the backend)."],
  ["Returning caller", "Use phone 202-555-0147 (seeded Jane Doe) — Ava detects the duplicate and offers to update instead; verify with DOB 03/15/1992."],
  ["Start over", "Say “let's start over” mid-call — the draft clears and Ava begins fresh."],
  ["Spanish", "Say “Hablo español” — Ava continues in Spanish and records the preferred language."],
  ["Appointment", "After saving, accept the offer to book a first visit — it appears under Appointments."],
];

export default function Developers() {
  const [out, setOut] = useState<Record<number, { status: string; body: string }>>({});
  const [busy, setBusy] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const run = async (i: number, e: Ep) => {
    setBusy(i);
    const t = performance.now();
    const r = await api(e.try!, { method: e.m, body: e.body });
    const ms = Math.round(performance.now() - t);
    setOut({ ...out, [i]: { status: `${r.error ? r.error.code : "OK"} · ${ms} ms`, body: JSON.stringify(r, null, 2).slice(0, 2500) } });
    setBusy(null);
  };
  const curl = `curl -s ${BASE}/patients?last_name=Doe \\\n  -H "X-API-Key: $API_KEY"`;
  return (
    <>
      <PageHeader eyebrow="Developers" title="REST API &" highlight="testing guide" subtitle="The voice agent and this dashboard use the same service layer and validation as the public API. Interactive OpenAPI docs live at /docs on the API host."
        actions={<a href={`${BASE}/docs`} target="_blank" rel="noreferrer"><Button variant="outline" icon={BookOpen}>OpenAPI docs</Button></a>} />
      {/* min-w-0 on the columns lets the long curl/JSON blocks scroll inside their box on phones instead of widening the page */}
      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr] [&>*]:min-w-0">
        <Card>
          <CardHeader title="Endpoints" subtitle={`Base URL ${BASE} · header X-API-Key · envelope {"data", "error"}`} icon={Code2} />
          <ul className="divide-y divide-line">
            {EPS.map((e, i) => (
              <li key={i} className="px-6 py-4">
                <div className="flex flex-wrap items-center gap-3">
                  <span className={cx("w-16 rounded-md py-0.5 text-center font-mono text-[11px] font-bold", MC[e.m])}>{e.m}</span>
                  <code className="font-mono text-[14px] font-medium text-ink-900">{e.p}</code>
                  {e.try && <Button size="sm" variant="ghost" icon={Play} loading={busy === i} onClick={() => run(i, e)} className="ml-auto border border-line">Try it</Button>}
                </div>
                <p className="mt-1.5 text-[13px] text-ink-500">{e.d}</p>
                {out[i] && (
                  <div className="mt-3 overflow-hidden rounded-xl bg-ink-950">
                    <div className="flex items-center justify-between border-b border-white/10 px-4 py-2"><span className="font-mono text-[11px] text-white/60">response</span><Badge tone={out[i].status.startsWith("OK") ? "ok" : "warn"}>{out[i].status}</Badge></div>
                    <pre className="scrollbar-thin max-h-72 overflow-auto p-4 font-mono text-[12px] leading-relaxed text-sky-100">{out[i].body}</pre>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Card>
        <div className="space-y-6">
          <Card>
            <CardHeader title="Quick start" icon={Code2} action={<button onClick={() => { navigator.clipboard.writeText(curl); setCopied(true); setTimeout(() => setCopied(false), 1500); }} aria-label={copied ? "Copied" : "Copy curl command"} title="Copy" className="-m-2.5 rounded-lg p-2.5 text-ink-400 hover:bg-canvas hover:text-ink-900">{copied ? <Check size={16} /> : <ClipboardCopy size={16} />}</button>} />
            <pre className="mx-6 mb-6 overflow-x-auto rounded-xl bg-ink-950 p-4 font-mono text-[12px] leading-relaxed text-sky-100">{curl}</pre>
          </Card>
          <Card>
            <CardHeader title="Testing guide" subtitle="Scenarios worth trying on the phone or in the browser" icon={FlaskConical} />
            <ol className="space-y-3 px-6 pb-6">
              {SCENARIOS.map(([t, d], i) => (
                <li key={t} className="flex gap-3">
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-gradient-to-br from-sky-brand to-violet-brand text-[11px] font-bold text-white">{i + 1}</span>
                  <div><p className="text-[13px] font-semibold text-ink-900">{t}</p><p className="text-[13px] text-ink-500">{d}</p></div>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      </div>
    </>
  );
}
