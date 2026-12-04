import os
import tempfile

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_db.name}",
    "API_KEY": "test-key",
    "VAPI_WEBHOOK_SECRET": "test-secret",
    "SEED_DEMO_DATA": "false",
    "GROQ_API_KEY": "",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

AUTH = {"X-API-Key": "test-key"}
HOOK = {"X-Vapi-Secret": "test-secret"}

VALID = {
    "first_name": "Jane", "last_name": "Doe", "date_of_birth": "03/15/1992", "sex": "Female",
    "phone_number": "(202) 555-0147", "address_line_1": "123 Main St", "city": "Austin",
    "state": "TX", "zip_code": "78701",
}


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def tool_call(client, call_id, name, args=None, number="+12025550147"):
    """Simulate exactly what Vapi POSTs for a tool call."""
    body = {"message": {
        "type": "tool-calls",
        "call": {"id": call_id, "type": "inboundPhoneCall", "customer": {"number": number}},
        "toolCallList": [{"id": f"tc-{name}", "type": "function", "function": {"name": name, "arguments": args or {}}}],
    }}
    r = client.post("/webhooks/vapi", json=body, headers=HOOK)
    assert r.status_code == 200, r.text
    import json
    return json.loads(r.json()["results"][0]["result"])
