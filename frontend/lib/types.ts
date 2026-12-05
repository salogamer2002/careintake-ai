export type Patient = {
  patient_id: string; first_name: string; last_name: string; date_of_birth: string; sex: string;
  phone_number: string; email: string | null; address_line_1: string; address_line_2: string | null;
  city: string; state: string; zip_code: string; insurance_provider: string | null;
  insurance_member_id: string | null; preferred_language: string; emergency_contact_name: string | null;
  emergency_contact_phone: string | null; source: string; created_at: string; updated_at: string; deleted_at: string | null;
};
export type TranscriptLine = { role: "agent" | "caller"; text: string; t?: number | null };
export type ToolEvent = { ts: string; tool: string; ok: boolean; detail: string; ms?: number | null };
export type Call = {
  id: string; provider: string; channel: string; caller_number: string | null; status: string; outcome: string;
  stage: string; mode: string; draft: Record<string, string>; draft_revision: number; reviewed_revision: number | null;
  patient_id: string | null; language: string; transcript: TranscriptLine[]; events: ToolEvent[]; summary: string | null;
  ended_reason: string | null; started_at: string; ended_at: string | null; duration_seconds: number | null;
};
export type Stats = {
  total_patients: number; registrations_today: number; voice_registrations: number; seed_patients: number;
  total_calls: number; active_calls: number; successful_calls: number; completion_rate: number | null /* already a percentage, 0–100 */;
  avg_call_seconds: number | null; outcomes: Record<string, number>; sources: Record<string, number>;
  languages: Record<string, number>; states: Record<string, number>; appointments: number;
  trend: { date: string; registrations: number; calls: number }[];
};
export type Appointment = {
  id: string; patient_id: string; patient_name: string | null; provider_name: string; slot_start: string;
  duration_minutes: number; reason: string | null; status: string; call_id: string | null; created_at: string;
};
export type PublicConfig = {
  phone_number: string | null; vapi_public_key: string | null; vapi_assistant_id: string | null;
  voice_stack: string; agent_name: string; version: string; auth_required: boolean;
};
export type ApiError = { code: string; message: string; details: { field: string | null; message: string }[] };
export type Envelope<T> = { data: T | null; error: ApiError | null; meta?: { total: number; limit: number; offset: number } };
