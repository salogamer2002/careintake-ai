"""Conversation-engine tests driven through the real Vapi webhook payload shape."""
from datetime import date, timedelta

from sqlalchemy.exc import OperationalError

from tests.conftest import AUTH, HOOK, tool_call

REQUIRED = {
    "first_name": "Jane", "last_name": "Davies", "date_of_birth": "03/15/1992", "sex": "female",
    "phone_number": "two zero two 5550147".replace("two zero two ", "202"), "address_line_1": "123 Main St",
    "city": "austin", "state": "Texas", "zip_code": "78701",
}


def count_patients(client):
    return client.get("/patients", headers=AUTH).json()["meta"]["total"]


def test_webhook_requires_secret(client):
    r = client.post("/webhooks/vapi", json={"message": {"type": "tool-calls"}})
    assert r.status_code == 401


def test_happy_path_with_correction_and_idempotent_save(client):
    # Out-of-order, multiple fields in one utterance
    r = tool_call(client, "c1", "update_patient_info", {"first_name": "Jane", "last_name": "Davies", "date_of_birth": "1992-03-15"})
    assert set(r["saved_fields"]) == {"first_name", "last_name", "date_of_birth"}
    assert "phone number" in r["missing_required_fields"]

    r = tool_call(client, "c1", "update_patient_info", {k: v for k, v in REQUIRED.items() if k not in ("first_name", "last_name", "date_of_birth")})
    assert r["missing_required_fields"] == []

    # Cannot save before a read-back
    assert tool_call(client, "c1", "submit_registration", {"caller_confirmed": True})["success"] is False

    review = tool_call(client, "c1", "review_registration")
    assert review["ready"] and "D-A-V-I-E-S" in review["readback"]

    # Spelled correction AFTER the read-back invalidates it
    r = tool_call(client, "c1", "update_patient_info", {"last_name": "D-A-V-I-S"})
    assert r["saved_fields"] == {"last_name": "Davis"}
    assert tool_call(client, "c1", "submit_registration", {"caller_confirmed": True})["success"] is False

    assert "D-A-V-I-S" in tool_call(client, "c1", "review_registration")["readback"]
    saved = tool_call(client, "c1", "submit_registration", {"caller_confirmed": True})
    assert saved["success"] and saved["first_name"] == "Jane"

    # Duplicate webhook delivery must not create a second row
    again = tool_call(client, "c1", "submit_registration", {"caller_confirmed": True})
    assert again["success"] and again.get("already_saved")
    assert count_patients(client) == 1

    patient = client.get(f"/patients/{saved['patient_id']}", headers=AUTH).json()["data"]
    assert patient["last_name"] == "Davis" and patient["source"] == "voice" and patient["state"] == "TX"

    call = client.get("/calls/c1", headers=AUTH).json()["data"]
    assert call["outcome"] == "registered" and call["patient_id"] == saved["patient_id"]


def test_invalid_values_are_reprompted_specifically(client):
    future = (date.today() + timedelta(days=10)).strftime("%m/%d/%Y")
    r = tool_call(client, "c2", "update_patient_info", {"first_name": "Ann", "phone_number": "555", "date_of_birth": future})
    assert set(r["invalid_fields"]) == {"phone_number", "date_of_birth"}
    assert "10-digit" in r["invalid_fields"]["phone_number"]["reason"]
    assert "future" in r["invalid_fields"]["date_of_birth"]["reason"]
    assert r["saved_fields"] == {"first_name": "Ann"}  # valid data is kept


def test_restart_clears_draft(client):
    tool_call(client, "c3", "update_patient_info", REQUIRED)
    assert tool_call(client, "c3", "restart_registration")["restarted"]
    assert "first name" in tool_call(client, "c3", "update_patient_info", {"sex": "male"})["missing_required_fields"]


def test_dropped_call_creates_no_patient(client):
    tool_call(client, "c4", "update_patient_info", REQUIRED)
    tool_call(client, "c4", "review_registration")
    client.post("/webhooks/vapi", headers=HOOK, json={"message": {
        "type": "end-of-call-report", "endedReason": "customer-ended-call",
        "call": {"id": "c4", "type": "inboundPhoneCall"},
        "artifact": {"messages": [{"role": "bot", "message": "Hi, this is Ava."}, {"role": "user", "message": "Hi"}]},
    }})
    assert count_patients(client) == 0
    call = client.get("/calls/c4", headers=AUTH).json()["data"]
    assert call["outcome"] == "incomplete" and call["status"] == "ended" and len(call["transcript"]) == 2


def test_database_failure_is_reported_not_hidden(client, monkeypatch):
    from app.services import patients
    tool_call(client, "c5", "update_patient_info", REQUIRED)
    tool_call(client, "c5", "review_registration")

    def boom(*a, **k):
        raise OperationalError("INSERT", {}, Exception("db down"))
    monkeypatch.setattr(patients, "create_patient", boom)
    r = tool_call(client, "c5", "submit_registration", {"caller_confirmed": True})
    assert r["success"] is False and "NOT saved" in r["message"]
    assert count_patients(client) == 0
    monkeypatch.undo()
    assert tool_call(client, "c5", "submit_registration", {"caller_confirmed": True})["success"]


def test_returning_caller_duplicate_detection_and_update(client):
    tool_call(client, "c6", "update_patient_info", REQUIRED)
    tool_call(client, "c6", "review_registration")
    pid = tool_call(client, "c6", "submit_registration", {"caller_confirmed": True})["patient_id"]

    r = tool_call(client, "c7", "update_patient_info", {"phone_number": "2025550147"})
    assert r["existing_record"]["names"] == ["Jane Davies"]

    assert tool_call(client, "c7", "use_existing_record", {"date_of_birth": "01/01/1990"})["verified"] is False
    assert tool_call(client, "c7", "use_existing_record", {"date_of_birth": "March 15, 1992"})["verified"] is True

    tool_call(client, "c7", "update_patient_info", {"address_line_1": "9 Oak Ave", "city": "Dallas"})
    tool_call(client, "c7", "review_registration")
    r = tool_call(client, "c7", "submit_registration", {"caller_confirmed": True})
    assert r["success"] and r["outcome"] == "updated" and r["patient_id"] == pid
    assert count_patients(client) == 1
    p = client.get(f"/patients/{pid}", headers=AUTH).json()["data"]
    assert p["city"] == "Dallas" and p["first_name"] == "Jane"


def test_appointment_booking_prevents_double_booking(client):
    tool_call(client, "c8", "update_patient_info", REQUIRED)
    tool_call(client, "c8", "review_registration")
    tool_call(client, "c8", "submit_registration", {"caller_confirmed": True})
    slots = tool_call(client, "c8", "get_appointment_slots", {"preference": "morning"})["slots"]
    assert slots
    slot = slots[0]["slot_id"]
    assert tool_call(client, "c8", "book_appointment", {"slot_id": slot})["booked"]
    second = tool_call(client, "c8", "book_appointment", {"slot_id": slot})
    assert second["booked"] is False and second["alternatives"]
    assert slot not in [s["slot_id"] for s in tool_call(client, "c8", "get_appointment_slots")["slots"]]


def test_spanish_language_flag(client):
    tool_call(client, "c9", "update_patient_info", {"conversation_language": "spanish", "preferred_language": "español"})
    call = client.get("/calls/c9", headers=AUTH).json()["data"]
    assert call["language"] == "Spanish" and call["draft"]["preferred_language"] == "Spanish"
