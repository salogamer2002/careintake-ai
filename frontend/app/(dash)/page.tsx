"use client";
import Link from "next/link";
import { ArrowUpRight, CalendarCheck, Clock, Mic, PhoneCall, Sparkles, TrendingUp, Users } from "lucide-react";
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PageHeader } from "@/components/shell";
import { HeroOrb, Reveal } from "@/components/motion";
import { Avatar, Badge, Button, Card, CardHeader, Empty, OUTCOME_LABEL, OUTCOME_TONE, SOURCE_LABEL, Skeleton } from "@/components/ui";
import { useApi } from "@/lib/api";
import { avatarColor, fmtDuration, fmtPhone, timeAgo } from "@/lib/format";
import type { Call, Patient, PublicConfig, Stats } from "@/lib/types";

const OUTCOME_COLORS: Record<string, string> = { registered: "#12a87a", updated: "#7a5cf0", incomplete: "#d98a06", failed: "#e0445b", in_progress: "#1c9ad6" };

function Spark({ data, color }: { data: number[]; color: string }) {
  if (data.length < 2 || !data.some(Boolean)) return <div className="h-8" />;
  const max = Math.max(...data, 1), w = 120, h = 32;
  const pts = data.map((v, i) => `${(i / (data.length - 1)) * w},${h - 2 - (v / max) * (h - 6)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-8 w-full" preserveAspectRatio="none" aria-hidden>
      <defs><linearGradient id={`sp${color.slice(1)}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".25" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      <polygon points={`0,${h} ${pts} ${w},${h}`} fill={`url(#sp${color.slice(1)})`} />
      <polyline points={pts} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function Kpi({ icon: Icon, label, value, hint, tone, spark }: { icon: typeof Users; label: string; value: React.ReactNode; hint: string; tone: string; spark?: number[] }) {
  return (
    <Card className="group relative overflow-hidden p-5 transition hover:-translate-y-0.5 hover:shadow-lift">
      <div className="absolute -right-8 -top-8 h-24 w-24 rounded-full opacity-[0.08] transition group-hover:opacity-[0.14]" style={{ background: tone }} />
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-ink-500">{label}</span>
        <span className="grid h-8 w-8 place-items-center rounded-lg" style={{ background: `${tone}18`, color: tone }}><Icon size={16} /></span>
      </div>
      <p className="mt-3 text-[32px] font-semibold leading-none tracking-tight text-ink-900 tabular">{value}</p>
      <p className="mt-2 text-[12px] text-ink-400">{hint}</p>
      {spark && <div className="mt-3 -mb-1"><Spark data={spark} color={tone} /></div>}
    </Card>
  );
}

export default function Overview() {
  const { data: s, loading } = useApi<Stats>("/stats", 10000);
  const { data: patients } = useApi<Patient[]>("/patients?limit=6", 10000);
  const { data: calls } = useApi<Call[]>("/calls?limit=6", 8000);
  const { data: cfg } = useApi<PublicConfig>("/config/public");
  const outcomeData = Object.entries(s?.outcomes ?? {}).map(([k, v]) => ({ name: OUTCOME_LABEL[k] ?? k, key: k, value: v }));
  const trend = (s?.trend ?? []).map((d) => ({ ...d, label: new Date(d.date + "T12:00:00").toLocaleDateString("en-US", { month: "short", day: "numeric" }) }));

  return (
    <>
      <PageHeader eyebrow="Operations overview" title="Front desk," highlight="on autopilot."
        subtitle="Every number below is computed live from the production database — no mock metrics."
        actions={<Link href="/voice" className="hidden lg:block"><Button variant="action" icon={Mic}>Talk to Ava</Button></Link>} />

      {/* Hero call card */}
      <Reveal>
      <Card className="card-glow relative mb-6 overflow-hidden bg-gradient-to-br from-white via-sky-soft/50 to-violet-soft/60 p-0">
        <div className="grid-fade absolute inset-0" />
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-violet-brand/15 blur-[90px]" />
        <div className="absolute -bottom-32 left-1/3 h-80 w-80 rounded-full bg-sky-brand/15 blur-[90px]" />
        <div className="relative flex flex-col gap-6 p-7 md:flex-row md:items-center md:justify-between lg:p-9">
          <div className="max-w-lg">
            <Badge tone="ok" dot className="mb-3">Agent online · English &amp; Español</Badge>
            <h2 className="text-[26px] font-semibold leading-snug tracking-tight text-ink-900 lg:text-[30px]">Call Ava and register as a new patient in about three minutes.</h2>
            <p className="mt-2 text-[14px] text-ink-500">Natural conversation, spelled-name capture, field-level validation, full read-back before anything is saved. Please use made-up details.</p>
          </div>
          <div className="pointer-events-none -my-10 hidden shrink-0 xl:block"><HeroOrb size={130} /></div>
          <div className="glass relative shrink-0 rounded-2xl border border-white p-5 shadow-lift md:min-w-[290px]">
            <p className="text-[12px] font-semibold uppercase tracking-[0.14em] text-sky-brand">{cfg?.phone_number ? "Registration line" : "Try it now"}</p>
            {cfg?.phone_number ? (
              <a href={`tel:+1${cfg.phone_number.replace(/\D/g, "").slice(-10)}`} className="mt-1 block font-mono text-[28px] font-semibold tracking-tight text-ink-900 tabular hover:text-sky-brand">{fmtPhone(cfg.phone_number)}</a>
            ) : (
              <p className="mt-1 text-[20px] font-semibold text-ink-900">In-browser voice call</p>
            )}
            <div className="mt-3 flex flex-wrap gap-1.5">{["Validated fields", "Read-back", "EN · ES"].map((t) => <span key={t} className="rounded-full bg-canvas px-2 py-0.5 text-[11px] font-medium text-ink-500 ring-1 ring-line">{t}</span>)}</div>
            <Link href="/voice" className="mt-1 inline-flex items-center gap-1.5 py-2 text-[13px] font-medium text-action hover:underline">Or talk in your browser <ArrowUpRight size={14} /></Link>
          </div>
        </div>
      </Card>
      </Reveal>

      <Reveal delay={0.08} className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {loading && !s ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-[132px] rounded-[18px]" />) : (
          <>
            <Kpi icon={Users} label="Active patients" value={s?.total_patients ?? 0} hint={`${s?.registrations_today ?? 0} registered today`} tone="#1c9ad6" spark={trend.map((d) => d.registrations)} />
            <Kpi icon={Sparkles} label="Registered by voice" value={s?.voice_registrations ?? 0} hint="Created through the phone agent" tone="#7a5cf0" spark={trend.map((d) => d.calls)} />
            <Kpi icon={TrendingUp} label="Call completion" value={s?.completion_rate != null ? `${Math.round(s.completion_rate)}%` : "—"} hint={`${s?.successful_calls ?? 0} of ${s?.total_calls ?? 0} calls saved a record`} tone="#12a87a" />
            <Kpi icon={Clock} label="Avg. call length" value={fmtDuration(s?.avg_call_seconds)} hint={`${s?.appointments ?? 0} appointment${(s?.appointments ?? 0) === 1 ? "" : "s"} booked`} tone="#f26a2e" />
          </>
        )}
      </Reveal>

      <Reveal delay={0.16} className="mb-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Registrations & calls" subtitle="Last 14 days" icon={TrendingUp} />
          <div className="h-[260px] px-3 pb-4">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trend} margin={{ left: -18, right: 12, top: 8 }}>
                <defs>
                  <linearGradient id="gReg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1c9ad6" stopOpacity={0.28} /><stop offset="1" stopColor="#1c9ad6" stopOpacity={0} /></linearGradient>
                  <linearGradient id="gCall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7a5cf0" stopOpacity={0.22} /><stop offset="1" stopColor="#7a5cf0" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid vertical={false} stroke="#eef2f8" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#8590b3" }} interval={1} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#8590b3" }} />
                <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e4eaf4", boxShadow: "0 8px 24px -8px rgba(11,27,77,.2)", fontSize: 12 }} />
                <Area type="monotone" dataKey="registrations" name="Registrations" stroke="#1c9ad6" strokeWidth={2.5} fill="url(#gReg)" />
                <Area type="monotone" dataKey="calls" name="Calls" stroke="#7a5cf0" strokeWidth={2.5} fill="url(#gCall)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardHeader title="Call outcomes" subtitle="All voice sessions" icon={PhoneCall} />
          {outcomeData.length ? (
            <div className="flex items-center gap-4 px-6 pb-6">
              <div className="h-[170px] w-[170px] shrink-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={outcomeData} dataKey="value" innerRadius={52} outerRadius={78} paddingAngle={3} stroke="none">
                      {outcomeData.map((d) => <Cell key={d.key} fill={OUTCOME_COLORS[d.key] ?? "#b6bfd8"} />)}
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <ul className="space-y-2.5 text-[13px]">
                {outcomeData.map((d) => (
                  <li key={d.key} className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: OUTCOME_COLORS[d.key] ?? "#b6bfd8" }} />
                    <span className="text-ink-500">{d.name}</span><span className="ml-auto pl-3 font-semibold text-ink-900 tabular">{d.value}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : <Empty icon={PhoneCall} title="No calls yet" body="Outcomes appear after the first conversation with Ava." />}
        </Card>
      </Reveal>

      <Reveal delay={0.24} className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Newest patients" icon={Users} action={<Link href="/patients" className="-my-2 py-2 text-[13px] font-medium text-sky-brand hover:underline">View all</Link>} />
          <ul className="divide-y divide-line px-2 pb-2">
            {(patients ?? []).map((p) => (
              <li key={p.patient_id}>
                <Link href={`/patients?id=${p.patient_id}`} className="flex items-center gap-3 rounded-xl px-4 py-3 hover:bg-canvas">
                  <Avatar first={p.first_name} last={p.last_name} color={avatarColor(p.patient_id)} />
                  <div className="min-w-0">
                    <p className="truncate text-[14px] font-medium text-ink-900">{p.first_name} {p.last_name}</p>
                    <p className="text-[12px] text-ink-400">{p.city}, {p.state} · {fmtPhone(p.phone_number)}</p>
                  </div>
                  <div className="ml-auto flex items-center gap-3">
                    <Badge tone={SOURCE_LABEL[p.source]?.tone}>{SOURCE_LABEL[p.source]?.label ?? p.source}</Badge>
                    <span className="hidden w-16 text-right text-[12px] text-ink-400 sm:block">{timeAgo(p.created_at)}</span>
                  </div>
                </Link>
              </li>
            ))}
            {patients && !patients.length && <Empty icon={Users} title="No patients yet" />}
          </ul>
        </Card>
        <Card>
          <CardHeader title="Recent calls" icon={CalendarCheck} action={<Link href="/calls" className="-my-2 py-2 text-[13px] font-medium text-sky-brand hover:underline">All transcripts</Link>} />
          <ul className="divide-y divide-line px-2 pb-2">
            {(calls ?? []).map((c) => (
              <li key={c.id}>
                <Link href={`/calls?id=${c.id}`} className="flex items-center gap-3 rounded-xl px-4 py-3 hover:bg-canvas">
                  <span className="grid h-9 w-9 place-items-center rounded-full bg-violet-soft text-violet-brand"><PhoneCall size={16} /></span>
                  <div className="min-w-0">
                    <p className="truncate text-[14px] font-medium text-ink-900">
                      {c.draft?.first_name ? `${c.draft.first_name} ${c.draft.last_name ?? ""}` : c.caller_number ? fmtPhone(c.caller_number) : "Web caller"}
                    </p>
                    <p className="text-[12px] text-ink-400">{c.channel === "web" ? "Browser" : "Phone"} · {fmtDuration(c.duration_seconds)} · {c.language}</p>
                  </div>
                  <div className="ml-auto flex items-center gap-3">
                    <Badge tone={OUTCOME_TONE[c.outcome] ?? "muted"} dot>{OUTCOME_LABEL[c.outcome] ?? c.outcome}</Badge>
                    <span className="hidden w-16 text-right text-[12px] text-ink-400 sm:block">{timeAgo(c.started_at)}</span>
                  </div>
                </Link>
              </li>
            ))}
            {calls && !calls.length && <Empty icon={PhoneCall} title="No calls yet" body="Call the number above or use the browser demo." />}
          </ul>
        </Card>
      </Reveal>
    </>
  );
}
