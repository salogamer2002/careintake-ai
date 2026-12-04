"use client";
import { cx } from "@/lib/format";
import type { LucideIcon } from "lucide-react";
import { Loader2 } from "lucide-react";

export function Card({ className, children, ...rest }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cx("card", className)} {...rest}>{children}</div>;
}

export function CardHeader({ title, subtitle, action, icon: Icon }: { title: string; subtitle?: string; action?: React.ReactNode; icon?: LucideIcon }) {
  return (
    <div className="flex items-start justify-between gap-4 px-6 pt-5 pb-3">
      <div className="flex items-center gap-3">
        {Icon && <span className="grid h-9 w-9 place-items-center rounded-xl bg-sky-soft text-sky-brand"><Icon size={18} /></span>}
        <div>
          <h3 className="text-[15px] font-semibold text-ink-900">{title}</h3>
          {subtitle && <p className="text-[13px] text-ink-500">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

const tones = {
  ok: "bg-ok-soft text-ok", warn: "bg-warn-soft text-warn", bad: "bg-bad-soft text-bad",
  sky: "bg-sky-soft text-sky-brand", violet: "bg-violet-soft text-violet-brand", muted: "bg-canvas text-ink-500 ring-1 ring-line",
} as const;
export type Tone = keyof typeof tones;

export function Badge({ tone = "muted", children, dot, className }: { tone?: Tone; children: React.ReactNode; dot?: boolean; className?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium whitespace-nowrap", tones[tone], className)}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "action" | "ghost" | "outline" | "danger"; size?: "sm" | "md" | "lg"; loading?: boolean; icon?: LucideIcon };
export function Button({ variant = "primary", size = "md", loading, icon: Icon, className, children, disabled, ...rest }: BtnProps) {
  const v = {
    primary: "bg-ink-900 text-white hover:bg-ink-700 shadow-sm",
    action: "bg-action text-white hover:bg-action-hover shadow-[0_8px_20px_-8px_rgba(242,106,46,0.7)]",
    ghost: "text-ink-700 hover:bg-canvas",
    outline: "border border-sky-brand/40 text-sky-brand hover:bg-sky-soft",
    danger: "bg-bad text-white hover:brightness-95",
  }[variant];
  const s = { sm: "h-8 px-3 text-[13px] rounded-lg gap-1.5", md: "h-10 px-4 text-sm rounded-xl gap-2", lg: "h-12 px-6 text-[15px] rounded-2xl gap-2.5" }[size];
  return (
    <button className={cx("focus-ring inline-flex items-center justify-center font-medium transition-all active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none", v, s, className)} disabled={disabled || loading} {...rest}>
      {loading ? <Loader2 size={16} className="animate-spin" /> : Icon ? <Icon size={size === "sm" ? 14 : 16} /> : null}
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("skeleton", className)} />;
}

export function Empty({ icon: Icon, title, body, action }: { icon: LucideIcon; title: string; body?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
      <span className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-sky-soft to-violet-soft text-sky-brand"><Icon size={24} /></span>
      <p className="font-semibold text-ink-900">{title}</p>
      {body && <p className="mt-1 max-w-sm text-sm text-ink-500">{body}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Input({ label, error, hint, className, ...rest }: React.InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string; hint?: string }) {
  return (
    <label className={cx("block", className)}>
      {label && <span className="mb-1.5 block text-[13px] font-medium text-ink-700">{label}{rest.required && <span className="text-action"> *</span>}</span>}
      <input
        className={cx("focus-ring h-10 w-full rounded-xl border bg-white px-3 text-sm text-ink-900 placeholder:text-ink-300 transition", error ? "border-bad" : "border-line hover:border-ink-300 focus:border-sky-brand")}
        {...rest}
      />
      {error ? <span className="mt-1 block text-[12px] text-bad">{error}</span> : hint ? <span className="mt-1 block text-[12px] text-ink-400">{hint}</span> : null}
    </label>
  );
}

export function Avatar({ first, last, color, size = 36 }: { first: string; last: string; color: string; size?: number }) {
  return (
    <span className="grid shrink-0 place-items-center rounded-full font-semibold text-white" style={{ width: size, height: size, fontSize: size * 0.36, background: `linear-gradient(135deg, ${color}, ${color}cc)` }}>
      {`${first[0] ?? ""}${last[0] ?? ""}`.toUpperCase()}
    </span>
  );
}

export const OUTCOME_TONE: Record<string, Tone> = { registered: "ok", updated: "violet", incomplete: "warn", failed: "bad", in_progress: "sky" };
export const OUTCOME_LABEL: Record<string, string> = { registered: "Registered", updated: "Updated record", incomplete: "Incomplete", failed: "Save failed", in_progress: "Live" };
export const SOURCE_LABEL: Record<string, { label: string; tone: Tone }> = {
  voice: { label: "Voice agent", tone: "violet" }, api: { label: "API", tone: "sky" }, dashboard: { label: "Dashboard", tone: "muted" }, seed: { label: "Demo seed", tone: "muted" },
};
