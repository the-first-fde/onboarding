import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from hr_ops.api import create_app
from hr_ops.contracts import HireConfirmedEvent
from hr_ops.persistence import AuditRecord, HandoffEvent, OnboardingCase, Outbox

ROOT = Path(__file__).resolve().parents[2]
AUTH = {"Authorization": "Bearer synthetic-test-only"}
ALLOWLIST = {
    "schema_version", "event_type", "event_id", "candidate_id", "employee_id",
    "confirmed_on", "start_on", "team_id", "leader_id", "employment_type",
    "work_mode", "probation_months", "experienced", "buddy_id",
    "laptop_required", "source_refs",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_HR_TOKEN", "synthetic-test-only")
    monkeypatch.setenv("ADAPTER_MODE", "mock")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'test.db'}")) as client:
        yield client


@pytest.fixture
def payload():
    return json.loads((ROOT / "data/fixtures/hire-confirmed.json").read_text())


def count(client, model):
    with client.app.state.factory() as session:
        return session.scalar(select(func.count()).select_from(model))


def test_F_020_AC_02_schema_file_matches_model():
    schema = json.loads((ROOT / "specs/contracts/hire-confirmed-event.schema.json").read_text())
    model_schema = HireConfirmedEvent.model_json_schema()
    assert set(schema["properties"]) == set(model_schema["properties"])
    assert set(schema["required"]) == set(model_schema["required"])
    assert schema["additionalProperties"] is False
    assert model_schema["additionalProperties"] is False


def test_F_020_AC_02_model_fields_match_allowlist():
    assert set(HireConfirmedEvent.model_fields) == ALLOWLIST


@pytest.mark.parametrize("key", ["salary", "offer_amount", "interview_score", "reference_text", "resume", "hr_approved", "actor"])
def test_F_020_AC_02_forbidden_fields_are_rejected_without_echo(client, payload, key):
    payload[key] = "SENSITIVE-MARKER"
    response = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    assert response.status_code == 422
    assert "SENSITIVE-MARKER" not in response.text
    assert key not in response.text
    assert count(client, HandoffEvent) == 0


def test_F_020_AC_02_unsupported_version_is_rejected(client, payload):
    payload["schema_version"] = 2
    response = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    assert response.status_code == 422
    assert count(client, HandoffEvent) == 0


def test_F_020_AC_02_identical_delivery_returns_same_case(client, payload):
    first = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    second = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    for model in (HandoffEvent, Outbox, AuditRecord):
        assert count(client, model) == 1


def test_F_020_AC_02_reordered_keys_return_same_case(client, payload):
    first = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    reversed_json = json.dumps(dict(reversed(list(payload.items()))))
    second = client.post(
        "/api/hire-confirmations", content=reversed_json,
        headers={**AUTH, "Content-Type": "application/json"},
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    for model in (HandoffEvent, Outbox, AuditRecord):
        assert count(client, model) == 1


def test_F_020_AC_02_same_candidate_different_event_is_rejected(client, payload):
    assert client.post("/api/hire-confirmations", json=payload, headers=AUTH).status_code == 200
    payload["event_id"] = str(uuid4())
    assert client.post("/api/hire-confirmations", json=payload, headers=AUTH).status_code == 409
    assert count(client, OnboardingCase) == 1


def test_F_020_AC_02_start_before_confirmation_is_rejected(client, payload):
    payload["start_on"] = "2000-01-01"
    response = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    assert response.status_code == 422
    for model in (HandoffEvent, OnboardingCase, Outbox, AuditRecord):
        assert count(client, model) == 0


def test_F_020_AC_02_changed_payload_preserves_event(client, payload):
    assert client.post("/api/hire-confirmations", json=payload, headers=AUTH).status_code == 200
    with client.app.state.factory() as session:
        event = session.get(HandoffEvent, payload["event_id"])
        original_payload, original_hash = event.payload, event.payload_hash
    payload["team_id"] = "different-team"
    assert client.post("/api/hire-confirmations", json=payload, headers=AUTH).status_code == 409
    with client.app.state.factory() as session:
        event = session.get(HandoffEvent, payload["event_id"])
        assert event.payload == original_payload
        assert event.payload_hash == original_hash


def test_F_020_AC_02_server_actor_and_normalized_hash(client, payload):
    assert client.post("/api/hire-confirmations", json=payload, headers=AUTH).status_code == 200
    normalized = HireConfirmedEvent(**payload).model_dump(mode="json")
    expected_hash = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
    with client.app.state.factory() as session:
        audit = session.scalar(select(AuditRecord))
        event = session.get(HandoffEvent, payload["event_id"])
        assert audit.actor == "demo-hr"
        assert audit.payload_hash == event.payload_hash == expected_hash
