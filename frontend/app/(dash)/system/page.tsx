"use client";
import { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Database, Mic, Phone, Server, XCircle } from "lucide-react";
import { PageHeader } from "@/components/shell";
import { Badge, Card, CardHeader } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { fmtPhone } from "@/lib/format";
import type { PublicConfig } from "@/lib/types";

type Health = { status: string; database: string; version: string; environment: string; time: string };

export default function SystemPage() {
  const { data: cfg } = useApi<PublicConfig>("/config/public");
  const [h, setH] = useState<{ data: Health | null; ms: number } | null>(null);
  useEffect(() => {
    const check = async () => { const t = performance.now(); const r = await api<Health>("/health"); setH({ data: r.data, ms: Math.round(performance.now() - t) }); };
    check(); const id = setInterval(check, 15000); return () => clearInterval(id);
  }, []);
  const checks = [
    { icon: Server, label: "REST API", ok: h?.data?.status === "ok", detail: h ? `${h.ms} ms round-trip · v${h.data?.version ?? "?"}` : "Checking…" },
    { icon: Database, label: "PostgreSQL (Supabase)", ok: h?.data?.database === "ok", detail: h?.data?.database === "ok" ? "Connected · RLS on · least-privilege role" : "Checking…" },
    { icon: Mic, label: "Browser voice", ok: !!(cfg?.vapi_public_key && cfg?.vapi_assistant_id), detail: cfg?.vapi_assistant_id ? "Vapi assistant configured" : "Not configured" },
    { icon: Phone, label: "Phone line", ok: !!cfg?.phone_number, detail: cfg?.phone_number ? fmtPhone(cfg.phone_number) : "Not provisioned" },
  ];
  const stack = [
    ["Telephony & orchestration", "Vapi (free U.S. number, streaming turn-taking, barge-in)"],
    ["Speech-to-text", "Deepgram Nova-3 · multilingual (EN/ES)"],
    ["Voice", "ElevenLabs Flash v2.5 · ~75 ms model latency"],
    ["Full voice pipeline", cfg?.voice_stack ?? "—"],
    ["Backend", "Python 3.12 · FastAPI · SQLAlchemy 2 · Pydantic v2"],
    ["Database", "Supabase PostgreSQL 17 · transaction pooler"],
    ["Dashboard", "Next.js 15 · React 19 · Tailwind v4"],
    ["Hosting", "Vercel (API + dashboard)"],
  ];
  return (
    <>
      <PageHeader eyebrow="Reliability" title="System" highlight="status" subtitle="Live checks against the deployed services. Refreshes every 15 seconds." />
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {checks.map(({ icon: Icon, label, ok, detail }) => (
          <Card key={label} className="p-5">
            <div className="flex items-center justify-between"><Icon size={18} className="text-ink-400" />{ok ? <CheckCircle2 size={18} className="text-ok" /> : <XCircle size={18} className="text-ink-300" />}</div>
            <p className="mt-4 text-[15px] font-semibold text-ink-900">{label}</p>
            <p className="mt-0.5 text-[12px] text-ink-500">{detail}</p>
            <Badge tone={ok ? "ok" : "muted"} dot className="mt-3">{ok ? "Operational" : "Unavailable"}</Badge>
          </Card>
        ))}
      </div>
      <Card>
        <CardHeader title="Architecture" subtitle="Every layer chosen for natural voice quality at zero cost" icon={Cpu} />
        <dl className="grid gap-x-10 px-6 pb-6 sm:grid-cols-2">
          {stack.map(([k, v]) => (
            <div key={k} className="flex gap-4 border-b border-line py-3"><dt className="w-48 shrink-0 text-[13px] text-ink-400">{k}</dt><dd className="text-[13px] font-medium text-ink-900">{v}</dd></div>
          ))}
        </dl>
      </Card>
    </>
  );
}
