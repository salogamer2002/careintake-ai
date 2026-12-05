"use client";
import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Bot, Clock, Globe2, PhoneCall, Sparkles, UserRound, Wrench } from "lucide-react";
import { PageHeader } from "@/components/shell";
import { Badge, Card, CardHeader, Empty, OUTCOME_LABEL, OUTCOME_TONE, Skeleton } from "@/components/ui";
import { useApi } from "@/lib/api";
import { cx, fmtDateTime, fmtDuration, fmtPhone, timeAgo } from "@/lib/format";
import type { Call } from "@/lib/types";

function Detail({ id }: { id: string }) {
  const { data: c, loading } = useApi<Call>(`/calls/${id}`, 4000);
  if (loading && !c) return <Card className="p-6"><Skeleton className="h-96" /></Card>;
  if (!c) return <Card><Empty icon={PhoneCall} title="Call not found" /></Card>;
  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[12px] font-semibold uppercase tracking-[0.12em] text-ink-400">{c.channel === "web" ? "Browser call" : "Phone call"} · {fmtDateTime(c.started_at)}</p>
            <h2 className="mt-1 text-[22px] font-semibold tracking-tight text-ink-900">
              {c.draft?.first_name ? `${c.draft.first_name} ${c.draft.last_name ?? ""}` : c.caller_number ? fmtPhone(c.caller_number) : "Unidentified caller"}
            </h2>
          </div>
          <Badge tone={OUTCOME_TONE[c.outcome]} dot className="px-3 py-1 text-[13px]">{OUTCOME_LABEL[c.outcome] ?? c.outcome}</Badge>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[{ i: Clock, l: "Duration", v: fmtDuration(c.duration_seconds) }, { i: Globe2, l: "Language", v: c.language },
            { i: PhoneCall, l: "Caller ID", v: c.caller_number ? fmtPhone(c.caller_number) : "—" }, { i: Wrench, l: "Tool calls", v: c.events?.length ?? 0 }].map(({ i: I, l, v }) => (
            <div key={l} className="rounded-xl bg-canvas px-4 py-3"><p className="flex items-center gap-1.5 text-[12px] text-ink-400"><I size={13} />{l}</p><p className="mt-1 text-[15px] font-semibold text-ink-900 tabular">{v}</p></div>
          ))}
        </div>
        {c.summary && (
          <div className="mt-5 rounded-xl border border-violet-brand/20 bg-violet-soft/60 p-4">
            <p className="mb-1 flex items-center gap-1.5 text-[12px] font-semibold text-violet-brand"><Sparkles size={13} /> AI summary</p>
            <p className="text-[14px] leading-relaxed text-ink-700">{c.summary}</p>
          </div>
        )}
        {c.patient_id && <Link href={`/patients?id=${c.patient_id}`} className="mt-4 inline-block text-[13px] font-semibold text-sky-brand hover:underline">Open patient record →</Link>}
        {c.ended_reason && <p className="mt-2 text-[12px] text-ink-400">Ended: {c.ended_reason}</p>}
      </Card>
      <div className="grid gap-6 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader title="Transcript" icon={Bot} />
          <div className="scrollbar-thin max-h-[560px] space-y-3 overflow-y-auto px-6 pb-6">
            {c.transcript?.length ? c.transcript.map((l, i) => (
              <div key={i} className={cx("flex gap-2.5", l.role === "caller" && "flex-row-reverse")}>
                <span className={cx("mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full", l.role === "agent" ? "bg-gradient-to-br from-sky-brand to-violet-brand text-white" : "bg-ink-900 text-white")}>
                  {l.role === "agent" ? <Bot size={14} /> : <UserRound size={14} />}
                </span>
                <div className={cx("max-w-[80%] rounded-2xl px-4 py-2.5 text-[14px] leading-relaxed", l.role === "agent" ? "rounded-tl-md bg-canvas text-ink-900" : "rounded-tr-md bg-ink-900 text-white")}>{l.text}</div>
              </div>
            )) : <p className="py-8 text-center text-[13px] text-ink-400">Transcript is stored when the call ends.</p>}
          </div>
        </Card>
        <Card>
          <CardHeader title="Tool timeline" subtitle="What the agent did, as the backend saw it" icon={Wrench} />
          <ol className="scrollbar-thin max-h-[560px] overflow-y-auto px-6 pb-5">
            {(c.events ?? []).map((e, i) => (
              <li key={i} className="flex gap-3 pb-4">
                <span className={cx("mt-1 h-2.5 w-2.5 shrink-0 rounded-full ring-4", e.ok ? "bg-ok ring-ok-soft" : "bg-warn ring-warn-soft")} />
                <div className="min-w-0">
                  <p className="font-mono text-[12px] font-semibold text-ink-900">{e.tool} <span className="font-sans font-normal text-ink-400">{new Date(e.ts).toLocaleTimeString()}{e.ms ? ` · ${Math.round(e.ms)}ms` : ""}</span></p>
                  <p className="break-words text-[12px] text-ink-500">{e.detail}</p>
                </div>
              </li>
            ))}
            {!c.events?.length && <p className="py-6 text-center text-[13px] text-ink-400">No tool calls recorded.</p>}
          </ol>
        </Card>
      </div>
    </div>
  );
}

function CallsInner() {
  const params = useSearchParams();
  const router = useRouter();
  const { data, loading } = useApi<Call[]>("/calls?limit=100", 6000);
  const id = params.get("id") ?? data?.[0]?.id ?? null;
  return (
    <>
      <PageHeader eyebrow="Conversations" title="Calls &" highlight="transcripts" subtitle="Every voice session with its full transcript, AI summary and the exact tool calls the agent made." />
      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        <Card className="h-fit overflow-hidden">
          <div className="border-b border-line px-5 py-3.5 text-[13px] font-semibold text-ink-900">{data?.length ?? 0} {data?.length === 1 ? "call" : "calls"}</div>
          <ul className="scrollbar-thin max-h-[720px] divide-y divide-line overflow-y-auto">
            {loading && !data && Array.from({ length: 5 }).map((_, i) => <li key={i} className="p-4"><Skeleton className="h-10" /></li>)}
            {(data ?? []).map((c) => (
              <li key={c.id}>
                <button onClick={() => router.replace(`/calls?id=${c.id}`, { scroll: false })}
                  className={cx("w-full px-5 py-3.5 text-left transition hover:bg-canvas", id === c.id && "bg-sky-soft/60")}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[14px] font-medium text-ink-900">{c.draft?.first_name ? `${c.draft.first_name} ${c.draft.last_name ?? ""}` : c.caller_number ? fmtPhone(c.caller_number) : "Web caller"}</span>
                    <Badge tone={OUTCOME_TONE[c.outcome]}>{OUTCOME_LABEL[c.outcome] ?? c.outcome}</Badge>
                  </div>
                  <p className="mt-0.5 text-[12px] text-ink-400">{timeAgo(c.started_at)} · {fmtDuration(c.duration_seconds)} · {c.channel === "web" ? "Browser" : "Phone"}</p>
                </button>
              </li>
            ))}
            {data && !data.length && <Empty icon={PhoneCall} title="No calls yet" body="Talk to Ava to create the first one." />}
          </ul>
        </Card>
        {id ? <Detail key={id} id={id} /> : !loading && <Card><Empty icon={PhoneCall} title="Select a call" /></Card>}
      </div>
    </>
  );
}
export default function CallsPage() { return <Suspense><CallsInner /></Suspense>; }
