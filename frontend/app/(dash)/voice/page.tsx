"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, Circle, Loader2, Mic, MicOff, PhoneOff, ShieldCheck, Sparkles, Wrench } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shell";
import { Badge, Button, Card, CardHeader, Empty } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { cx, fmtPhone } from "@/lib/format";
import type { Call, PublicConfig } from "@/lib/types";

type Line = { role: "agent" | "caller"; text: string; partial?: boolean };
type Status = "idle" | "connecting" | "live" | "ended";

const FIELDS: { key: string; label: string; required?: boolean }[] = [
  { key: "first_name", label: "First name", required: true }, { key: "last_name", label: "Last name", required: true },
  { key: "date_of_birth", label: "Date of birth", required: true }, { key: "sex", label: "Sex", required: true },
  { key: "phone_number", label: "Phone", required: true }, { key: "address_line_1", label: "Street address", required: true },
  { key: "address_line_2", label: "Apt / unit" }, { key: "city", label: "City", required: true },
  { key: "state", label: "State", required: true }, { key: "zip_code", label: "ZIP", required: true },
  { key: "email", label: "Email" }, { key: "insurance_provider", label: "Insurance" }, { key: "insurance_member_id", label: "Member ID" },
  { key: "emergency_contact_name", label: "Emergency contact" }, { key: "emergency_contact_phone", label: "Emergency phone" },
  { key: "preferred_language", label: "Language" },
];
const STAGES = [
  { key: "collecting", label: "Collecting" }, { key: "optional_offer", label: "Extras" },
  { key: "reviewing", label: "Read-back" }, { key: "saved", label: "Saved" },
];

function fmtVal(k: string, v?: string) {
  if (!v) return "";
  if (k.endsWith("phone") || k === "phone_number") return fmtPhone(v);
  if (k === "date_of_birth" && /^\d{4}-\d{2}-\d{2}$/.test(v)) { const [y, m, d] = v.split("-"); return `${m}/${d}/${y}`; }
  return v;
}

function Orb({ status, level, speaking }: { status: Status; level: number; speaking: boolean }) {
  const live = status === "live";
  const scale = live ? 1 + Math.min(level, 1) * 0.35 : 1;
  return (
    <div className="relative grid h-[260px] w-[260px] place-items-center">
      {live && [0, 1, 2].map((i) => (
        <span key={i} className="absolute inset-6 rounded-full border border-sky-brand/30 animate-pulse-ring" style={{ animationDelay: `${i * 0.8}s` }} />
      ))}
      <motion.div animate={{ scale }} transition={{ type: "spring", stiffness: 260, damping: 18, mass: 0.6 }}
        className={cx("relative h-[170px] w-[170px] rounded-full", status === "idle" || status === "ended" ? "opacity-90" : "")}
        style={{ background: "conic-gradient(from 210deg, #1c9ad6, #7a5cf0, #c084fc, #1c9ad6)", boxShadow: live ? "0 30px 80px -20px rgba(122,92,240,.65), inset 0 -20px 50px rgba(7,18,51,.35)" : "0 24px 60px -24px rgba(28,154,214,.5), inset 0 -20px 50px rgba(7,18,51,.3)" }}>
        <motion.div className="absolute inset-0 rounded-full mix-blend-screen" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: live ? 6 : 18, ease: "linear" }}
          style={{ background: "radial-gradient(circle at 30% 25%, rgba(255,255,255,.75), transparent 38%), radial-gradient(circle at 70% 80%, rgba(28,154,214,.6), transparent 45%)" }} />
        <div className="absolute inset-0 grid place-items-center text-white">
          {status === "connecting" ? <Loader2 className="animate-spin" size={30} /> : live ? (
            <div className="flex h-8 items-end gap-1">
              {[0.6, 1, 0.75, 0.9, 0.5].map((m, i) => (
                <motion.span key={i} className="w-1.5 rounded-full bg-white/90" animate={{ height: speaking ? [8, 8 + 22 * m, 8] : 6 + level * 26 * m }} transition={speaking ? { repeat: Infinity, duration: 0.6 + i * 0.08 } : { duration: 0.1 }} />
              ))}
            </div>
          ) : <Mic size={34} />}
        </div>
      </motion.div>
    </div>
  );
}

/** Vapi/Daily errors arrive as nested objects ({ error: { msg } }, { errorMsg }, Error…); flatten to text. */
function describeError(e: unknown): string {
  if (!e) return "unknown error";
  if (typeof e === "string") return e;
  if (e instanceof Error) return e.message;
  const o = e as Record<string, unknown>;
  for (const k of ["errorMsg", "msg", "message"]) if (typeof o[k] === "string") return o[k] as string;
  if (o.error) return describeError(o.error);
  try { return JSON.stringify(e); } catch { return String(e); }
}

export default function VoicePage() {
  // Re-checked periodically so a page opened before configuration never stays stuck on "unavailable".
  const { data: cfg, loading: cfgLoading } = useApi<PublicConfig>("/config/public", 30000);
  const vapiRef = useRef<import("@vapi-ai/web").default | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [level, setLevel] = useState(0);
  const [speaking, setSpeaking] = useState(false);
  const [muted, setMuted] = useState(false);
  const [lines, setLines] = useState<Line[]>([]);
  const [callId, setCallId] = useState<string | null>(null);
  const [call, setCall] = useState<Call | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const scroller = useRef<HTMLDivElement>(null);
  const ready = !!(cfg?.vapi_public_key && cfg?.vapi_assistant_id);

  // Poll the backend's view of this call: draft fields, stage, tool events (same data the phone line produces).
  useEffect(() => {
    if (!callId) return;
    let stop = false;
    const tick = async () => {
      const r = await api<Call>(`/calls/${callId}`);
      if (!stop && r.data) setCall(r.data);
    };
    tick();
    const id = setInterval(tick, status === "live" ? 1500 : 5000);
    const end = status === "ended" ? setTimeout(() => clearInterval(id), 20000) : undefined;
    return () => { stop = true; clearInterval(id); if (end) clearTimeout(end); };
  }, [callId, status]);

  useEffect(() => {
    if (status !== "live") return;
    const t0 = Date.now() - elapsed * 1000;
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 500);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" }); }, [lines]);
  useEffect(() => () => { vapiRef.current?.stop(); }, []);

  // Daily (Vapi's WebRTC layer) logs "Meeting ended due to ejection" via console.error every time the
  // assistant hangs up. It is a normal end of call, but Next's dev overlay shows it as an error, so drop
  // just that message while this page is open. Every other console.error still goes through.
  useEffect(() => {
    const original = console.error;
    console.error = (...args: unknown[]) => {
      const text = args.map((a) => (typeof a === "string" ? a : a instanceof Error ? a.message : "")).join(" ");
      if (/meeting ended due to ejection|meeting has ended/i.test(text)) return;
      original(...args);
    };
    return () => { console.error = original; };
  }, []);

  const start = useCallback(async () => {
    if (!cfg?.vapi_public_key || !cfg.vapi_assistant_id) return;
    setStatus("connecting"); setLines([]); setCall(null); setCallId(null); setElapsed(0); setMuted(false);
    const { default: Vapi } = await import("@vapi-ai/web");
    const vapi = vapiRef.current ?? new Vapi(cfg.vapi_public_key);
    vapiRef.current = vapi;
    vapi.removeAllListeners();
    vapi.on("call-start", () => setStatus("live"));
    vapi.on("call-end", () => { setStatus("ended"); setSpeaking(false); setLevel(0); });
    vapi.on("speech-start", () => setSpeaking(true));
    vapi.on("speech-end", () => setSpeaking(false));
    vapi.on("volume-level", (v: number) => setLevel(v));
    vapi.on("error", (e: unknown) => {
      // When Ava hangs up, the WebRTC room is closed and the SDK reports it as an "ejection" error.
      // That's a normal end of call, not a failure — treat it like call-end.
      const msg = describeError(e);
      setSpeaking(false); setLevel(0); setStatus("ended");
      if (/eject|meeting has ended|meeting ended/i.test(msg)) return;
      console.warn("Voice call error:", msg);
      toast.error("Voice connection problem — please try again.");
    });
    vapi.on("message", (m: { type?: string; role?: string; transcriptType?: string; transcript?: string }) => {
      if (m.type !== "transcript" || !m.transcript) return;
      const role = m.role === "assistant" ? "agent" : "caller";
      setLines((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last && last.partial && last.role === role) next.pop();
        next.push({ role, text: m.transcript!, partial: m.transcriptType === "partial" });
        return next;
      });
    });
    try {
      const c = await vapi.start(cfg.vapi_assistant_id);
      if (c?.id) setCallId(c.id);
    } catch (e) {
      console.warn("Voice call failed to start:", describeError(e));
      toast.error("Couldn't start the call. Check microphone permission.");
      setStatus("idle");
    }
  }, [cfg]);

  const stop = () => { vapiRef.current?.stop(); };
  const toggleMute = () => { const m = !muted; vapiRef.current?.setMuted(m); setMuted(m); };

  const draft = call?.draft ?? {};
  const requiredDone = FIELDS.filter((f) => f.required && draft[f.key]).length;
  const requiredTotal = FIELDS.filter((f) => f.required).length;
  const stageIdx = Math.max(0, STAGES.findIndex((s) => s.key === (call?.stage === "scheduling" ? "saved" : call?.stage)));
  const mm = String(Math.floor(elapsed / 60)).padStart(2, "0"), ss = String(elapsed % 60).padStart(2, "0");

  return (
    <>
      <PageHeader eyebrow="Voice agent" title="Talk to" highlight="Ava."
        subtitle="Run a real registration in your browser — the exact same agent, tools and database as the phone line. Use made-up details."
        actions={cfg?.phone_number ? <Badge tone="sky" className="px-3 py-1.5 text-[13px]">Phone: {fmtPhone(cfg.phone_number)}</Badge> : null} />

      <div className="grid gap-6 xl:grid-cols-[1.15fr_1fr]">
        <Card className="card-glow relative overflow-hidden">
          <div className="grid-fade pointer-events-none absolute inset-x-0 top-0 h-[420px]" />
          <div className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-sky-brand/12 blur-[100px]" />
          <div className="pointer-events-none absolute -right-24 top-16 h-96 w-96 rounded-full bg-violet-brand/12 blur-[100px]" />
          <div className="relative flex flex-col items-center px-6 pb-6 pt-8">
            <div className="mb-1 flex items-center gap-2">
              <Badge tone={status === "live" ? "ok" : status === "connecting" ? "sky" : "muted"} dot>
                {status === "live" ? (speaking ? "Ava is speaking" : "Listening") : status === "connecting" ? "Connecting…" : status === "ended" ? "Call ended" : "Ready"}
              </Badge>
              {(status === "live" || status === "ended") && <span className="font-mono text-[13px] text-ink-500 tabular">{mm}:{ss}</span>}
            </div>
            <Orb status={status} level={level} speaking={speaking} />
            {cfgLoading ? null : !ready ? (
              <div className="max-w-md rounded-2xl border border-line bg-white/80 px-5 py-4 text-center text-[14px] text-ink-700 shadow-card">
                Browser calling is unavailable right now.
                {cfg?.phone_number ? <> Call Ava instead at <a className="font-semibold text-sky-brand hover:underline" href={`tel:${cfg.phone_number}`}>{fmtPhone(cfg.phone_number)}</a>.</> : " Please try again in a moment."}
              </div>
            ) : status === "live" || status === "connecting" ? (
              <div className="flex items-center gap-3">
                <Button variant="ghost" size="lg" icon={muted ? MicOff : Mic} onClick={toggleMute} disabled={status !== "live"} className="border border-line bg-white">{muted ? "Unmute" : "Mute"}</Button>
                <Button variant="danger" size="lg" icon={PhoneOff} onClick={stop}>End call</Button>
              </div>
            ) : (
              <Button variant="action" size="lg" icon={Mic} onClick={start} className="px-8">{status === "ended" ? "Start a new call" : "Start voice registration"}</Button>
            )}
            <p className="mt-3 text-[12px] text-ink-400">Uses your microphone · ElevenLabs voice · Deepgram Nova-3 · English &amp; Spanish</p>
          </div>

          <div className="relative border-t border-line">
            <div className="flex items-center justify-between px-6 py-3">
              <p className="text-[13px] font-semibold text-ink-900">Live transcript</p>
              {call?.language && call.language !== "English" && <Badge tone="violet">{call.language}</Badge>}
            </div>
            <div ref={scroller} className="scrollbar-thin h-[340px] space-y-3 overflow-y-auto px-6 pb-6">
              {!lines.length && <p className="pt-10 text-center text-[13px] text-ink-400">The conversation will appear here as you speak.</p>}
              <AnimatePresence initial={false}>
                {lines.map((l, i) => (
                  <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className={cx("flex", l.role === "caller" ? "justify-end" : "justify-start")}>
                    <div className={cx("max-w-[80%] rounded-2xl px-4 py-2.5 text-[14px] leading-relaxed",
                      l.role === "caller" ? "rounded-br-md bg-gradient-to-br from-sky-brand to-violet-brand text-white" : "rounded-bl-md bg-canvas text-ink-900 ring-1 ring-line",
                      l.partial && "opacity-60")}>
                      {l.text}
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          </div>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Registration progress" subtitle="Server-side draft, updated as Ava's tools run" icon={ShieldCheck}
              action={<span className="text-[13px] font-semibold text-ink-900 tabular">{requiredDone}/{requiredTotal}</span>} />
            <div className="px-6">
              <div className="mb-5 flex items-center gap-2">
                {STAGES.map((s, i) => (
                  <div key={s.key} className="flex flex-1 flex-col gap-1.5">
                    <div className={cx("h-1.5 rounded-full transition-all", call && i <= stageIdx ? "bg-gradient-to-r from-sky-brand to-violet-brand" : "bg-line")} />
                    <span className={cx("text-[11px] font-medium", call && i <= stageIdx ? "text-ink-900" : "text-ink-400")}>{s.label}</span>
                  </div>
                ))}
              </div>
            </div>
            <ul className="grid grid-cols-1 gap-x-6 px-6 pb-5 sm:grid-cols-2">
              {FIELDS.map((f) => {
                const v = fmtVal(f.key, draft[f.key]);
                return (
                  <li key={f.key} className="flex items-center gap-2.5 border-b border-line/70 py-2.5 last:border-0">
                    {v ? <CheckCircle2 size={16} className="shrink-0 text-ok" /> : <Circle size={16} className={cx("shrink-0", f.required ? "text-ink-300" : "text-line")} />}
                    <span className="w-[108px] shrink-0 text-[12px] text-ink-400">{f.label}{f.required && !v && <span className="text-action"> *</span>}</span>
                    <motion.span key={v} initial={{ opacity: 0, x: -4 }} animate={{ opacity: 1, x: 0 }} className="truncate text-[13px] font-medium text-ink-900">{v || ""}</motion.span>
                  </li>
                );
              })}
            </ul>
            {call?.patient_id && (
              <div className="mx-6 mb-6 flex items-center justify-between rounded-xl bg-ok-soft px-4 py-3">
                <span className="flex items-center gap-2 text-[13px] font-medium text-ok"><CheckCircle2 size={16} /> {call.outcome === "updated" ? "Existing record updated" : "Patient record saved"}</span>
                <Link href={`/patients?id=${call.patient_id}`} className="text-[13px] font-semibold text-ok hover:underline">Open record →</Link>
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Agent activity" subtitle="Every tool call, validated by the backend" icon={Wrench} />
            {call?.events?.length ? (
              <ol className="scrollbar-thin max-h-[300px] space-y-0 overflow-y-auto px-6 pb-5">
                {[...call.events].reverse().map((e, i) => (
                  <li key={i} className="relative flex gap-3 pb-4 pl-1">
                    <span className={cx("mt-1 h-2.5 w-2.5 shrink-0 rounded-full ring-4", e.ok ? "bg-ok ring-ok-soft" : "bg-warn ring-warn-soft")} />
                    <div className="min-w-0">
                      <p className="font-mono text-[12px] font-semibold text-ink-900">{e.tool}<span className="ml-2 font-sans font-normal text-ink-400">{new Date(e.ts).toLocaleTimeString()}</span></p>
                      <p className="text-[12px] text-ink-500">{e.detail}</p>
                    </div>
                  </li>
                ))}
              </ol>
            ) : <Empty icon={Sparkles} title="Waiting for the conversation" body="Field captures, validation errors, read-back and the final save show up here live." />}
          </Card>
        </div>
      </div>
    </>
  );
}
