from datetime import date, timedelta

import pytest

from tests.conftest import AUTH, VALID


def create(client, **overrides):
    return client.post("/patients", json={**VALID, **overrides}, headers=AUTH)


def test_health_is_public(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["data"]["database"] == "ok"


def test_auth_required(client):
    assert client.get("/patients").status_code == 401
    assert client.get("/patients").json()["error"]["code"] == "UNAUTHORIZED"


def test_create_returns_201_envelope_and_normalises(client):
    r = create(client, first_name="mary-ann", last_name="o'brien", state="texas", phone_number="+1 202.555.0147")
    assert r.status_code == 201
    body = r.json()
    assert body["error"] is None
    p = body["data"]
    assert p["patient_id"]
    assert (p["first_name"], p["last_name"]) == ("Mary-Ann", "O'Brien")
    assert p["state"] == "TX"
    assert p["phone_number"] == "2025550147"
    assert p["date_of_birth"] == "1992-03-15"
    assert p["preferred_language"] == "English"
    assert p["created_at"] and p["updated_at"] and p["deleted_at"] is None


@pytest.mark.parametrize("field,value", [
    ("phone_number", "555-0147"),
    ("date_of_birth", (date.today() + timedelta(days=1)).strftime("%m/%d/%Y")),
    ("date_of_birth", "02/30/2001"),
    ("state", "ZZ"),
    ("zip_code", "1234"),
    ("first_name", "J4ne"),
    ("first_name", "x" * 51),
    ("sex", "robot"),
    ("email", "not-an-email"),
    ("emergency_contact_phone", "123"),
])
def test_invalid_fields_return_422_with_field_details(client, field, value):
    r = create(client, **{field: value})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == field for d in err["details"])


def test_missing_required_fields(client):
    r = client.post("/patients", json={"first_name": "Jane"}, headers=AUTH)
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"last_name", "date_of_birth", "zip_code"} <= fields


def test_unknown_fields_and_bad_json_rejected(client):
    assert create(client, ssn="123-45-6789").status_code == 422
    r = client.post("/patients", content="{bad json", headers={**AUTH, "Content-Type": "application/json"})
    assert r.status_code == 400


def test_zip_plus_four_and_optional_fields(client):
    r = create(client, zip_code="787011234", email="Jane.Doe@Example.com", insurance_member_id="w12-345 678",
               emergency_contact_name="john doe", emergency_contact_phone="2025550199")
    p = r.json()["data"]
    assert p["zip_code"] == "78701-1234"
    assert p["email"] == "jane.doe@example.com"
    assert p["insurance_member_id"] == "W12345678"
    assert p["emergency_contact_name"] == "John Doe"


def test_get_filter_update_delete_lifecycle(client):
    pid = create(client).json()["data"]["patient_id"]
    create(client, first_name="Sam", last_name="Lee", phone_number="3125550100", date_of_birth="1980-01-01")

    assert client.get(f"/patients/{pid}", headers=AUTH).json()["data"]["first_name"] == "Jane"
    assert len(client.get("/patients?last_name=doe", headers=AUTH).json()["data"]) == 1
    assert len(client.get("/patients?date_of_birth=03/15/1992", headers=AUTH).json()["data"]) == 1
    assert len(client.get("/patients?phone_number=(312) 555-0100", headers=AUTH).json()["data"]) == 1
    assert client.get("/patients", headers=AUTH).json()["meta"]["total"] == 2

    # Partial update keeps other fields
    r = client.put(f"/patients/{pid}", json={"last_name": "Davis"}, headers=AUTH)
    assert r.status_code == 200
    assert r.json()["data"]["last_name"] == "Davis" and r.json()["data"]["city"] == "Austin"
    assert client.put(f"/patients/{pid}", json={"zip_code": "12"}, headers=AUTH).status_code == 422
    assert client.put(f"/patients/{pid}", json={}, headers=AUTH).status_code == 400

    # Soft delete: hidden from reads, row retained with deleted_at
    r = client.delete(f"/patients/{pid}", headers=AUTH)
    assert r.status_code == 200 and r.json()["data"]["deleted_at"]
    assert client.get(f"/patients/{pid}", headers=AUTH).status_code == 404
    assert client.get("/patients", headers=AUTH).json()["meta"]["total"] == 1
    assert client.delete(f"/patients/{pid}", headers=AUTH).status_code == 404


def test_not_found_and_bad_ids(client):
    assert client.get("/patients/00000000-0000-0000-0000-000000000000", headers=AUTH).status_code == 404
    assert client.get("/patients/not-a-uuid", headers=AUTH).status_code == 400
    assert client.get("/patients?date_of_birth=notadate", headers=AUTH).status_code == 400


def test_data_survives_new_app_instance(client):
    """Scenario D: persistence across restarts (new client = new lifespan)."""
    from fastapi.testclient import TestClient
    from app.main import app
    pid = create(client).json()["data"]["patient_id"]
    with TestClient(app) as fresh:
        assert fresh.get(f"/patients/{pid}", headers=AUTH).status_code == 200


def test_stats_are_real(client):
    create(client)
    s = client.get("/stats", headers=AUTH).json()["data"]
    assert s["total_patients"] == 1 and s["registrations_today"] == 1 and len(s["trend"]) == 14
