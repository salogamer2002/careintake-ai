"use client";
import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { CalendarDays, ChevronLeft, ChevronRight, Filter, Mail, MapPin, Pencil, Phone, PhoneCall, Plus, Search, ShieldCheck, Trash2, UserRound, Users, X } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shell";
import { PatientForm } from "@/components/patient-form";
import { Avatar, Badge, Button, Card, Empty, Input, OUTCOME_LABEL, OUTCOME_TONE, SOURCE_LABEL, Skeleton } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { age, avatarColor, cx, fmtDate, fmtDateTime, fmtDob, fmtDuration, fmtPhone } from "@/lib/format";
import type { Call, Patient } from "@/lib/types";

const PAGE = 12;

function Row({ label, value, icon: Icon }: { label: string; value?: React.ReactNode; icon?: typeof Phone }) {
  return (
    <div className="flex gap-3 py-2.5">
      {Icon ? <Icon size={15} className="mt-0.5 shrink-0 text-ink-300" /> : <span className="w-[15px]" />}
      <span className="w-32 shrink-0 text-[13px] text-ink-400">{label}</span>
      <span className="min-w-0 break-words text-[13px] font-medium text-ink-900">{value || <span className="font-normal text-ink-300">—</span>}</span>
    </div>
  );
}

function Drawer({ id, onClose, onEdit, onDeleted }: { id: string; onClose: () => void; onEdit: (p: Patient) => void; onDeleted: () => void }) {
  const { data: p, loading } = useApi<Patient>(`/patients/${id}`);
  const { data: calls } = useApi<Call[]>(`/patients/${id}/calls`);
  const [confirm, setConfirm] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const del = async () => {
    const r = await api(`/patients/${id}`, { method: "DELETE" });
    if (r.error) return toast.error(r.error.message);
    toast.success("Patient archived (soft delete)");
    onDeleted();
  };
  return (
    <div className="fixed inset-0 z-40" onClick={onClose}>
      <div className="absolute inset-0 bg-ink-950/30 backdrop-blur-[2px]" />
      <aside onClick={(e) => e.stopPropagation()} className="scrollbar-thin absolute inset-y-0 right-0 w-full max-w-[520px] overflow-y-auto overscroll-contain bg-white shadow-lift">
        {loading || !p ? <div className="space-y-4 p-6"><Skeleton className="h-16" /><Skeleton className="h-64" /></div> : (
          <>
            <div className="relative overflow-hidden border-b border-line bg-gradient-to-br from-sky-soft via-white to-violet-soft px-6 pb-6 pt-5">
              <div className="relative flex items-start justify-between">
                <Badge tone={SOURCE_LABEL[p.source]?.tone} >{SOURCE_LABEL[p.source]?.label ?? p.source}</Badge>
                <button aria-label="Close" onClick={onClose} className="rounded-lg p-1.5 text-ink-400 hover:bg-white hover:text-ink-900"><X size={18} /></button>
              </div>
              <div className="relative mt-4 flex items-center gap-4">
                <Avatar first={p.first_name} last={p.last_name} color={avatarColor(p.patient_id)} size={56} />
                <div>
                  <h2 className="text-[22px] font-semibold tracking-tight text-ink-900">{p.first_name} {p.last_name}</h2>
                  <p className="text-[13px] text-ink-500">{age(p.date_of_birth)} yrs · {p.sex} · DOB {fmtDob(p.date_of_birth)}</p>
                </div>
              </div>
              <div className="relative mt-5 flex gap-2">
                <Button size="sm" variant="action" icon={Pencil} onClick={() => onEdit(p)}>Edit</Button>
                {confirm ? (
                  <><Button size="sm" variant="danger" onClick={del}>Confirm archive</Button><Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>Cancel</Button></>
                ) : <Button size="sm" variant="ghost" icon={Trash2} className="border border-line bg-white" onClick={() => setConfirm(true)}>Archive</Button>}
              </div>
            </div>
            <div className="divide-y divide-line px-6">
              <div className="py-3">
                <Row icon={Phone} label="Phone" value={fmtPhone(p.phone_number)} />
                <Row icon={Mail} label="Email" value={p.email} />
                <Row icon={MapPin} label="Address" value={<>{p.address_line_1}{p.address_line_2 ? `, ${p.address_line_2}` : ""}<br />{p.city}, {p.state} {p.zip_code}</>} />
                <Row icon={UserRound} label="Language" value={p.preferred_language} />
              </div>
              <div className="py-3">
                <Row icon={ShieldCheck} label="Insurance" value={p.insurance_provider} />
                <Row label="Member ID" value={p.insurance_member_id && <span className="font-mono">{p.insurance_member_id}</span>} />
                <Row icon={Users} label="Emergency contact" value={p.emergency_contact_name && `${p.emergency_contact_name}${p.emergency_contact_phone ? ` · ${fmtPhone(p.emergency_contact_phone)}` : ""}`} />
              </div>
              <div className="py-3">
                <Row icon={CalendarDays} label="Created" value={fmtDateTime(p.created_at)} />
                <Row label="Last updated" value={fmtDateTime(p.updated_at)} />
                <Row label="Patient ID" value={<span className="font-mono text-[12px]">{p.patient_id}</span>} />
              </div>
              <div className="py-4">
                <p className="mb-3 text-[13px] font-semibold text-ink-900">Voice calls</p>
                {calls?.length ? calls.map((c) => (
                  <Link key={c.id} href={`/calls?id=${c.id}`} className="mb-2 flex items-center gap-3 rounded-xl border border-line px-3 py-2.5 hover:bg-canvas">
                    <PhoneCall size={15} className="text-violet-brand" />
                    <span className="text-[13px] text-ink-700">{fmtDateTime(c.started_at)} · {fmtDuration(c.duration_seconds)}</span>
                    <Badge tone={OUTCOME_TONE[c.outcome]} className="ml-auto">{OUTCOME_LABEL[c.outcome] ?? c.outcome}</Badge>
                  </Link>
                )) : <p className="text-[13px] text-ink-400">No calls linked to this patient.</p>}
              </div>
            </div>
          </>
        )}
      </aside>
    </div>
  );
}

function PatientsInner() {
  const router = useRouter();
  const params = useSearchParams();
  const openId = params.get("id");
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState({ last_name: "", date_of_birth: "", phone_number: "" });
  const [page, setPage] = useState(0);
  const [form, setForm] = useState<{ open: boolean; patient?: Patient | null }>({ open: false });
  const [nonce, setNonce] = useState(0);

  useEffect(() => { const t = setTimeout(() => { setDebounced(q); setPage(0); }, 300); return () => clearTimeout(t); }, [q]);
  const path = useMemo(() => {
    const sp = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) });
    if (debounced) sp.set("q", debounced);
    Object.entries(filters).forEach(([k, v]) => v && sp.set(k, v));
    sp.set("_", String(nonce));
    return `/patients?${sp}`;
  }, [debounced, filters, page, nonce]);
  const { data, meta, loading, error } = useApi<Patient[]>(path, 15000);
  const total = meta?.total ?? 0;
  const setOpen = (id: string | null) => router.replace(id ? `/patients?id=${id}` : "/patients", { scroll: false });
  const activeFilters = Object.values(filters).filter(Boolean).length;

  return (
    <>
      <PageHeader eyebrow="Records" title="Patients" subtitle="Every record created by phone, API or this dashboard. Deletes are soft — data is never destroyed."
        actions={<Button variant="action" icon={Plus} onClick={() => setForm({ open: true, patient: null })}>New patient</Button>} />
      <Card>
        <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-300" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, phone, email, city…"
              className="focus-ring h-10 w-full rounded-xl border border-line bg-canvas/60 pl-9 pr-3 text-sm focus:border-sky-brand focus:bg-white" />
          </div>
          <Button variant={activeFilters ? "outline" : "ghost"} icon={Filter} onClick={() => setShowFilters(!showFilters)} className="border border-line">
            Filters{activeFilters ? ` (${activeFilters})` : ""}
          </Button>
        </div>
        {showFilters && (
          <div className="grid gap-3 border-b border-line bg-canvas/50 p-4 sm:grid-cols-4">
            <Input label="Last name" value={filters.last_name} onChange={(e) => { setFilters({ ...filters, last_name: e.target.value }); setPage(0); }} />
            <Input label="Date of birth" placeholder="MM/DD/YYYY" value={filters.date_of_birth} onChange={(e) => { setFilters({ ...filters, date_of_birth: e.target.value }); setPage(0); }} />
            <Input label="Phone number" value={filters.phone_number} onChange={(e) => { setFilters({ ...filters, phone_number: e.target.value }); setPage(0); }} />
            <div className="flex items-end"><Button variant="ghost" onClick={() => setFilters({ last_name: "", date_of_birth: "", phone_number: "" })}>Clear filters</Button></div>
          </div>
        )}
        {error && <div className="mx-4 mt-4 rounded-xl bg-bad-soft px-4 py-3 text-[13px] text-bad">{error.message}</div>}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-left">
            <thead>
              <tr className="text-[12px] uppercase tracking-[0.08em] text-ink-400">
                {["Patient", "Date of birth", "Phone", "Location", "Insurance", "Source", "Created"].map((h) => <th key={h} className="px-5 py-3 font-medium">{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {loading && !data ? Array.from({ length: 6 }).map((_, i) => (
                <tr key={i}><td colSpan={7} className="px-5 py-3"><Skeleton className="h-9" /></td></tr>
              )) : (data ?? []).map((p) => (
                <tr key={p.patient_id} onClick={() => setOpen(p.patient_id)} className={cx("cursor-pointer transition hover:bg-canvas/80", openId === p.patient_id && "bg-sky-soft/50")}>
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-3">
                      <Avatar first={p.first_name} last={p.last_name} color={avatarColor(p.patient_id)} size={34} />
                      <div><p className="text-[14px] font-medium text-ink-900">{p.first_name} {p.last_name}</p><p className="text-[12px] text-ink-400">{p.sex} · {p.preferred_language}</p></div>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-[13px] text-ink-700 tabular">{fmtDob(p.date_of_birth)}<span className="ml-1.5 text-ink-400">({age(p.date_of_birth)})</span></td>
                  <td className="whitespace-nowrap px-5 py-3 font-mono text-[13px] text-ink-700">{fmtPhone(p.phone_number)}</td>
                  <td className="px-5 py-3 text-[13px] text-ink-700">{p.city}, {p.state}</td>
                  <td className="px-5 py-3 text-[13px] text-ink-700">{p.insurance_provider ?? <span className="text-ink-300">—</span>}</td>
                  <td className="whitespace-nowrap px-5 py-3"><Badge tone={SOURCE_LABEL[p.source]?.tone}>{SOURCE_LABEL[p.source]?.label ?? p.source}</Badge></td>
                  <td className="whitespace-nowrap px-5 py-3 text-[13px] text-ink-500">{fmtDate(p.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {data && !data.length && <Empty icon={Users} title="No patients match" body="Try a different search or clear the filters." />}
        </div>
        <div className="flex items-center justify-between border-t border-line px-5 py-3 text-[13px] text-ink-500">
          <span className="tabular">{total ? `${page * PAGE + 1}–${Math.min((page + 1) * PAGE, total)} of ${total}` : "0 results"}</span>
          <div className="flex gap-1">
            <Button size="sm" variant="ghost" icon={ChevronLeft} disabled={page === 0} onClick={() => setPage(page - 1)}>Prev</Button>
            <Button size="sm" variant="ghost" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next <ChevronRight size={14} /></Button>
          </div>
        </div>
      </Card>
      {openId && <Drawer key={`${openId}-${nonce}`} id={openId} onClose={() => setOpen(null)} onEdit={(p) => setForm({ open: true, patient: p })} onDeleted={() => { setOpen(null); setNonce(nonce + 1); }} />}
      {form.open && <PatientForm patient={form.patient} onClose={() => setForm({ open: false })} onSaved={(p) => { setForm({ open: false }); setNonce(nonce + 1); setOpen(p.patient_id); }} />}
    </>
  );
}

export default function PatientsPage() {
  return <Suspense><PatientsInner /></Suspense>;
}
