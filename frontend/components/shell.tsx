"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Activity, CalendarDays, Code2, LayoutDashboard, LogOut, Menu, PhoneCall, Server, Sparkles, Users, X } from "lucide-react";
import { cx, fmtPhone } from "@/lib/format";
import { useApi } from "@/lib/api";
import type { PublicConfig } from "@/lib/types";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/voice", label: "Voice Agent", icon: Sparkles, badge: "Live" },
  { href: "/patients", label: "Patients", icon: Users },
  { href: "/calls", label: "Calls & Transcripts", icon: PhoneCall },
  { href: "/appointments", label: "Appointments", icon: CalendarDays },
  { href: "/developers", label: "API Explorer", icon: Code2 },
  { href: "/system", label: "System Status", icon: Server },
];

export function Logo({ light }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-sky-brand to-violet-brand shadow-[0_6px_16px_-6px_rgba(122,92,240,0.6)]">
        <svg viewBox="0 0 64 64" className="h-5 w-5"><path d="M20 34v-4M27 40V24M34 44V20M41 38V26M48 33v-2" stroke="#fff" strokeWidth="5" strokeLinecap="round" /></svg>
      </span>
      <div className="leading-tight">
        <p className={cx("text-[15px] font-semibold tracking-tight", light ? "text-white" : "text-ink-900")}>CareIntake <span className="text-gradient">AI</span></p>
        <p className={cx("text-[11px]", light ? "text-white/60" : "text-ink-400")}>Voice patient registration</p>
      </div>
    </div>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const { data: cfg } = useApi<PublicConfig>("/config/public");
  const logout = async () => { await fetch("/api/session", { method: "DELETE" }); window.location.href = "/login"; };
  return (
    <div className="flex h-full flex-col">
      <div className="px-5 pt-6 pb-7"><Logo /></div>
      <nav className="flex-1 space-y-1 px-3">
        {NAV.map(({ href, label, icon: Icon, badge }) => {
          const active = href === "/" ? path === "/" : path.startsWith(href);
          return (
            <Link key={href} href={href} onClick={onNavigate}
              className={cx("focus-ring group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[14px] font-medium transition",
                active ? "bg-sky-soft text-ink-900" : "text-ink-500 hover:bg-canvas hover:text-ink-900")}>
              {active && <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-gradient-to-b from-sky-brand to-violet-brand" />}
              <Icon size={18} className={active ? "text-sky-brand" : "text-ink-400 group-hover:text-ink-700"} />
              {label}
              {badge && <span className="ml-auto rounded-full bg-gradient-to-r from-sky-brand to-violet-brand px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">{badge}</span>}
            </Link>
          );
        })}
      </nav>
      <div className="m-3 rounded-2xl border border-line bg-gradient-to-br from-sky-soft to-violet-soft p-4">
        <div className="mb-2 flex items-center gap-2 text-[12px] text-ink-500"><Activity size={13} className="text-ok" /> Ava is answering</div>
        <p className="font-mono text-[15px] font-semibold text-ink-900 tabular">{cfg?.phone_number ? fmtPhone(cfg.phone_number) : "Browser demo"}</p>
        <p className="mt-1 text-[11px] text-ink-400">{cfg?.phone_number ? "Call to register by voice" : "Phone line pending provisioning"}</p>
      </div>
      <button onClick={logout} className="focus-ring mx-3 mb-4 flex items-center gap-2 rounded-xl px-3 py-2 text-[13px] text-ink-400 hover:bg-white/60 hover:text-ink-700">
        <LogOut size={15} /> Sign out
      </button>
    </div>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="bg-mesh min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[264px] border-r border-line/70 bg-white/80 backdrop-blur-xl lg:block"><Sidebar /></aside>
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-white/80 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Logo />
        <button aria-label="Open menu" onClick={() => setOpen(true)} className="focus-ring rounded-lg p-2 text-ink-700"><Menu size={20} /></button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/40" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-[280px] bg-canvas shadow-lift">
            <button aria-label="Close menu" onClick={() => setOpen(false)} className="absolute right-3 top-5 rounded-lg p-2 text-ink-500"><X size={18} /></button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}
      <main className="lg:pl-[264px]">
        <div className="mx-auto max-w-[1360px] px-4 pb-16 pt-6 sm:px-8 lg:pt-9">{children}</div>
        <footer className="mx-auto max-w-[1360px] px-4 pb-8 text-[12px] text-ink-400 sm:px-8">
          Independent technical demo built for an engineering assessment — not an official CareCloud product. Fictional data only; not HIPAA-certified.
        </footer>
      </main>
    </div>
  );
}

export function PageHeader({ eyebrow, title, highlight, subtitle, actions }: { eyebrow?: string; title: string; highlight?: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && <p className="mb-2 text-[12px] font-semibold uppercase tracking-[0.14em] text-sky-brand">{eyebrow}</p>}
        <h1 className="text-[30px] font-semibold leading-tight tracking-tight text-ink-900 sm:text-[34px]">
          {title} {highlight && <span className="text-gradient">{highlight}</span>}
        </h1>
        {subtitle && <p className="mt-2 max-w-2xl text-[15px] text-ink-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
