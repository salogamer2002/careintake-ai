#!/usr/bin/env python3
"""End-to-end check of a deployed API: replays a full Vapi call (exact webhook shapes) and verifies the result.

Usage: BACKEND_URL=... API_KEY=... VAPI_WEBHOOK_SECRET=... python scripts/live_e2e.py
Creates one fictional patient/call/appointment tagged with call id 'e2e-<ts>' (printed at the end).
"""
import json, os, sys, time
import httpx

B, KEY, SECRET = os.environ["BACKEND_URL"].rstrip("/"), os.environ["API_KEY"], os.environ["VAPI_WEBHOOK_SECRET"]
CID = f"e2e-{int(time.time())}"
c = httpx.Client(timeout=40)
ok_count = 0

def tool(name, args=None):
    body = {"message": {"type": "tool-calls", "call": {"id": CID, "type": "inboundPhoneCall", "customer": {"number": "+14155550188"}},
            "toolCallList": [{"id": f"tc-{name}", "type": "function", "function": {"name": name, "arguments": args or {}}}]}}
    t = time.perf_counter()
    r = c.post(f"{B}/webhooks/vapi", json=body, headers={"x-vapi-secret": SECRET})
    r.raise_for_status()
    return json.loads(r.json()["results"][0]["result"]), round((time.perf_counter() - t) * 1000)

def check(label, cond, ms=None):
    global ok_count
    print(f"{'PASS' if cond else 'FAIL'}  {label}" + (f"  ({ms} ms)" if ms is not None else ""))
    if not cond: sys.exit(1)
    ok_count += 1

r, ms = tool("update_patient_info", {"first_name": "Maya", "last_name": "O-K-A-F-O-R", "date_of_birth": "07/22/1994"})
check("caller gives name (spelled) + DOB in one breath", r["saved_fields"].get("last_name") == "Okafor", ms)
r, ms = tool("update_patient_info", {"phone_number": "415555018"})
check("9-digit phone rejected with a speakable reason", "phone_number" in r["invalid_fields"], ms)
r, ms = tool("update_patient_info", {"sex": "female", "phone_number": "415-555-0188", "address_line_1": "500 Howard Street",
                                     "city": "san francisco", "state": "California", "zip_code": "94105"})
check("remaining fields accepted, nothing missing", r["missing_required_fields"] == [], ms)
check("agent told not to re-ask collected fields", "first name" in " ".join(r.get("already_collected_do_not_ask_again", [])))
r, ms = tool("submit_registration", {"caller_confirmed": True})
check("save blocked before any read-back", r["success"] is False, ms)
r, ms = tool("review_registration")
check("read-back generated (last name spelled out)", r["ready"] and "O-K-A-F-O-R" in r["readback"], ms)
tool("update_patient_info", {"zip_code": "94107"})
r, ms = tool("submit_registration", {"caller_confirmed": True})
check("correction after read-back blocks the save until re-read", r["success"] is False, ms)
r, ms = tool("review_registration")
check("second read-back includes corrected ZIP", "94107" in r["readback"].replace(" ", "").replace(",", "") or "9 4 1 0 7" in r["readback"], ms)
r, ms = tool("submit_registration", {"caller_confirmed": True})
check("confirmed save succeeds", r["success"] is True, ms)
pid = r["patient_id"]
r2, _ = tool("submit_registration", {"caller_confirmed": True})
check("repeated save is idempotent (no duplicate)", r2.get("already_saved") is True)
p = c.get(f"{B}/patients/{pid}", headers={"X-API-Key": KEY}).json()["data"]
check("record readable via REST API, normalised", p["last_name"] == "Okafor" and p["state"] == "CA" and p["zip_code"] == "94107" and p["source"] == "voice")
r, ms = tool("get_appointment_slots", {"preference": "morning"})
check("appointment slots offered", len(r["slots"]) > 0, ms)
r, ms = tool("book_appointment", {"slot_id": r["slots"][0]["slot_id"], "reason": "New patient visit"})
check("appointment booked", r["booked"] is True, ms)
c.post(f"{B}/webhooks/vapi", headers={"x-vapi-secret": SECRET}, json={"message": {
    "type": "end-of-call-report", "endedReason": "assistant-ended-call", "call": {"id": CID, "type": "inboundPhoneCall"},
    "artifact": {"messages": [{"role": "bot", "message": "Hi, thanks for calling CareIntake!"}, {"role": "user", "message": "Hi, I'd like to register."},
                              {"role": "bot", "message": "You're all set, Maya."}]}}})
call = c.get(f"{B}/calls/{CID}", headers={"X-API-Key": KEY}).json()["data"]
check("call stored with outcome + transcript", call["outcome"] == "registered" and len(call["transcript"]) == 3 and call["patient_id"] == pid)
print(f"\n{ok_count} checks passed · call id {CID} · patient {pid}")
