"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ArrowRight, Lock, Mic, ShieldCheck, Sparkles } from "lucide-react";
import { Logo } from "@/components/shell";
import { HeroOrb } from "@/components/motion";
import { Button } from "@/components/ui";

function LoginForm() {
  const params = useSearchParams();
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr("");
    const r = await fetch("/api/session", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: pw }) });
    if (r.ok) window.location.href = params.get("next") || "/";
    else { setErr("That passcode didn't match. Check the reviewer notes."); setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      <label className="block">
        <span className="mb-1.5 block text-[13px] font-medium text-ink-700">Reviewer passcode</span>
        <div className="relative">
          <Lock size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-300" />
          <input type="password" autoFocus value={pw} onChange={(e) => setPw(e.target.value)} placeholder="careintake-…"
            className="focus-ring h-12 w-full rounded-xl border border-line bg-white pl-10 pr-3 text-[15px] focus:border-sky-brand" />
        </div>
        {err && <span className="mt-1.5 block text-[13px] text-bad">{err}</span>}
      </label>
      <Button type="submit" variant="action" size="lg" className="w-full" loading={busy}>Open dashboard <ArrowRight size={16} /></Button>
    </form>
  );
}

export default function LoginPage() {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="relative hidden overflow-hidden bg-gradient-to-br from-sky-soft via-white to-violet-soft p-12 lg:flex lg:flex-col">
        <div className="absolute -right-40 -top-40 h-[520px] w-[520px] rounded-full bg-violet-brand/15 blur-[120px]" />
        <div className="absolute -bottom-40 -left-20 h-[480px] w-[480px] rounded-full bg-sky-brand/15 blur-[120px]" />
        <div className="grid-fade absolute inset-0" />
        <div className="relative"><Logo /></div>
        <div className="relative mt-10 flex justify-center"><HeroOrb size={170} /></div>
        <div className="relative mt-auto max-w-lg">
          <p className="mb-4 text-[12px] font-semibold uppercase tracking-[0.16em] text-sky-brand">Voice AI · Patient intake</p>
          <h1 className="text-[44px] font-semibold leading-[1.08] tracking-tight text-ink-900">
            Registration that <span className="text-gradient">sounds human</span> and saves clean data.
          </h1>
          <p className="mt-5 text-[16px] leading-relaxed text-ink-500">Ava answers the phone, collects demographics conversationally, validates every field, reads it back, and writes a verified record — visible here in real time.</p>
          <div className="mt-10 grid grid-cols-3 gap-3">
            {[{ i: Mic, t: "Natural voice", s: "ElevenLabs + Deepgram" }, { i: ShieldCheck, t: "Server-side truth", s: "Validated & confirmed" }, { i: Sparkles, t: "Live ops view", s: "Transcripts & metrics" }].map(({ i: I, t, s }) => (
              <div key={t} className="rounded-2xl border border-line bg-white/80 p-4 shadow-card backdrop-blur">
                <I size={18} className="mb-3 text-sky-brand" />
                <p className="text-[14px] font-medium text-ink-900">{t}</p>
                <p className="text-[12px] text-ink-400">{s}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
      <section className="bg-mesh flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-10 lg:hidden"><Logo /></div>
          <h2 className="text-[26px] font-semibold tracking-tight text-ink-900">Welcome back</h2>
          <p className="mb-8 mt-1 text-[15px] text-ink-500">Enter the reviewer passcode from the submission notes.</p>
          <Suspense><LoginForm /></Suspense>
          <p className="mt-10 text-[12px] leading-relaxed text-ink-400">Independent technical demo for an engineering assessment. Not an official CareCloud product. Uses fictional data only.</p>
        </div>
      </section>
    </div>
  );
}
