"use client";
import Link from "next/link";
import { CalendarDays, Clock, Stethoscope } from "lucide-react";
import { PageHeader } from "@/components/shell";
import { Badge, Card, CardHeader, Empty, Skeleton } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Appointment } from "@/lib/types";

type Slot = { slot_id: string; start: string; provider: string; spoken: string };
const day = (iso: string) => new Date(iso).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
const time = (iso: string) => new Date(iso).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });

export default function AppointmentsPage() {
  const { data: appts, loading } = useApi<Appointment[]>("/appointments", 10000);
  const { data: slots } = useApi<Slot[]>("/appointments/slots", 30000);
  return (
    <>
      <PageHeader eyebrow="Scheduling" title="First" highlight="appointments" subtitle="After saving a registration, Ava offers to book a first visit from (demo) provider availability. Double-booking is blocked by a database constraint." />
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader title="Booked visits" icon={CalendarDays} subtitle={`${appts?.length ?? 0} total`} />
          {loading && !appts ? <div className="p-6"><Skeleton className="h-40" /></div> : appts?.length ? (
            <ul className="divide-y divide-line px-2 pb-2">
              {appts.map((a) => (
                <li key={a.id} className="flex items-center gap-4 rounded-xl px-4 py-3.5">
                  <div className="w-16 shrink-0 rounded-xl bg-gradient-to-br from-sky-soft to-violet-soft py-2 text-center">
                    <p className="text-[11px] font-semibold uppercase text-sky-brand">{new Date(a.slot_start).toLocaleDateString("en-US", { month: "short" })}</p>
                    <p className="text-[20px] font-semibold leading-none text-ink-900">{new Date(a.slot_start).getDate()}</p>
                  </div>
                  <div className="min-w-0 flex-1">
                    <Link href={`/patients?id=${a.patient_id}`} className="text-[14px] font-medium text-ink-900 hover:text-sky-brand">{a.patient_name ?? "Patient"}</Link>
                    <p className="text-[12px] text-ink-400">{time(a.slot_start)} · {a.duration_minutes} min · {a.provider_name}{a.reason ? ` · ${a.reason}` : ""}</p>
                  </div>
                  <Badge tone={a.call_id ? "violet" : "sky"}>{a.call_id ? "Booked by Ava" : "Booked via API"}</Badge>
                </li>
              ))}
            </ul>
          ) : <Empty icon={CalendarDays} title="No appointments yet" body="Finish a voice registration and accept Ava's offer to book a first visit." />}
        </Card>
        <Card>
          <CardHeader title="Next open slots" icon={Clock} subtitle="Demo availability, Mon–Fri" />
          <ul className="space-y-2 px-6 pb-6">
            {(slots ?? []).map((s) => (
              <li key={s.slot_id} className="flex items-center gap-3 rounded-xl border border-line px-4 py-3">
                <Stethoscope size={16} className="text-sky-brand" />
                <div><p className="text-[13px] font-medium text-ink-900">{day(s.start)} · {time(s.start)}</p><p className="text-[12px] text-ink-400">{s.provider}</p></div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
