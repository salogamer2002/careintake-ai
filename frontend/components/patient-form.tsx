"use client";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { toast } from "sonner";
import { Button, Input } from "@/components/ui";
import { api } from "@/lib/api";
import type { Patient } from "@/lib/types";

const blank = {
  first_name: "", last_name: "", date_of_birth: "", sex: "", phone_number: "", email: "", address_line_1: "", address_line_2: "",
  city: "", state: "", zip_code: "", insurance_provider: "", insurance_member_id: "", preferred_language: "English",
  emergency_contact_name: "", emergency_contact_phone: "",
};
type Form = typeof blank;
const OPTIONAL = new Set(["email", "address_line_2", "insurance_provider", "insurance_member_id", "emergency_contact_name", "emergency_contact_phone"]);

export function PatientForm({ patient, onClose, onSaved }: { patient?: Patient | null; onClose: () => void; onSaved: (p: Patient) => void }) {
  // Escape closes the form. Capture phase + stopImmediatePropagation so a panel underneath does not also close.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopImmediatePropagation(); onClose(); } };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);
  const init: Form = patient
    ? (Object.fromEntries(Object.keys(blank).map((k) => {
        const v = (patient as unknown as Record<string, string | null>)[k];
        if (k === "date_of_birth" && v) { const [y, m, d] = v.split("-"); return [k, `${m}/${d}/${y}`]; }
        return [k, v ?? ""];
      })) as Form)
    : blank;
  const [f, setF] = useState<Form>(init);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => { setF({ ...f, [k]: e.target.value }); setErrors({ ...errors, [k]: "" }); };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const body: Record<string, string | null> = {};
    for (const [k, v] of Object.entries(f)) {
      if (patient && v === (init as Record<string, string>)[k]) continue; // PUT sends only changes
      body[k] = v.trim() === "" && OPTIONAL.has(k) ? null : v;
    }
    if (patient && !Object.keys(body).length) { onClose(); return; }
    const r = await api<Patient>(patient ? `/patients/${patient.patient_id}` : "/patients", { method: patient ? "PUT" : "POST", body: JSON.stringify(body) });
    setBusy(false);
    if (r.data) { toast.success(patient ? "Patient updated" : "Patient created"); onSaved(r.data); return; }
    const errs: Record<string, string> = {};
    r.error?.details?.forEach((d) => { if (d.field) errs[d.field] = d.message; });
    setErrors(errs);
    toast.error(r.error?.message ?? "Couldn't save");
  };

  const I = (k: keyof Form, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Input label={label} value={f[k]} onChange={set(k)} error={errors[k]} required={!OPTIONAL.has(k) && k !== "preferred_language"} {...props} />
  );

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto overscroll-contain bg-ink-950/40 p-4 backdrop-blur-sm sm:p-10" onClick={onClose}>
      <form onSubmit={submit} onClick={(e) => e.stopPropagation()} className="card w-full max-w-3xl shadow-lift" noValidate>
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <div>
            <h2 className="text-[18px] font-semibold text-ink-900">{patient ? `Edit ${patient.first_name} ${patient.last_name}` : "New patient"}</h2>
            <p className="text-[13px] text-ink-500">Validated server-side by the same rules the voice agent uses.</p>
          </div>
          <button type="button" aria-label="Close" onClick={onClose} className="focus-ring rounded-lg p-2 text-ink-400 hover:bg-canvas"><X size={18} /></button>
        </div>
        <div className="space-y-6 px-6 py-5">
          <section>
            <p className="mb-3 text-[12px] font-semibold uppercase tracking-[0.12em] text-ink-400">Identity</p>
            <div className="grid gap-4 sm:grid-cols-2">
              {I("first_name", "First name")}{I("last_name", "Last name")}
              {I("date_of_birth", "Date of birth", { placeholder: "MM/DD/YYYY" })}
              <label className="block">
                <span className="mb-1.5 block text-[13px] font-medium text-ink-700">Sex<span className="text-action"> *</span></span>
                <select value={f.sex} onChange={set("sex")} className={`focus-ring h-10 w-full rounded-xl border bg-white px-3 text-sm ${errors.sex ? "border-bad" : "border-line"}`}>
                  <option value="">Select…</option>{["Male", "Female", "Other", "Decline to Answer"].map((s) => <option key={s}>{s}</option>)}
                </select>
                {errors.sex && <span className="mt-1 block text-[12px] text-bad">{errors.sex}</span>}
              </label>
            </div>
          </section>
          <section>
            <p className="mb-3 text-[12px] font-semibold uppercase tracking-[0.12em] text-ink-400">Contact &amp; address</p>
            <div className="grid gap-4 sm:grid-cols-2">
              {I("phone_number", "Phone", { placeholder: "(555) 555-0123" })}{I("email", "Email", { type: "email" })}
              {I("address_line_1", "Street address")}{I("address_line_2", "Apt / unit")}
              {I("city", "City")}
              <div className="grid grid-cols-2 gap-4">{I("state", "State", { placeholder: "CA" })}{I("zip_code", "ZIP")}</div>
            </div>
          </section>
          <section>
            <p className="mb-3 text-[12px] font-semibold uppercase tracking-[0.12em] text-ink-400">Optional</p>
            <div className="grid gap-4 sm:grid-cols-2">
              {I("insurance_provider", "Insurance provider")}{I("insurance_member_id", "Member ID")}
              {I("emergency_contact_name", "Emergency contact")}{I("emergency_contact_phone", "Emergency contact phone")}
              {I("preferred_language", "Preferred language")}
            </div>
          </section>
        </div>
        <div className="flex justify-end gap-2 border-t border-line px-6 py-4">
          <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="action" loading={busy}>{patient ? "Save changes" : "Create patient"}</Button>
        </div>
      </form>
    </div>
  );
}
