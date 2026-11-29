import json
import logging
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from hr_ops import data_policy
from hr_ops.api import create_app
from hr_ops.contracts import HireConfirmedEvent
from hr_ops.persistence import AuditRecord, HandoffEvent, OnboardingCase, Outbox, CaseAccess

ROOT = Path(__file__).resolve().parents[2]
MARKER = "SENSITIVE-MARKER"
URL_MARKER = "postgresql://marker-user:marker-pass@marker-host/db"
AUTH = {"Authorization": "Bearer synthetic-test-only"}


@pytest.fixture
def payload():
    return json.loads((ROOT / "data/fixtures/hire-confirmed.json").read_text())


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_HR_TOKEN", "synthetic-test-only")
    monkeypatch.setenv("ADAPTER_MODE", "mock")
    db_path = tmp_path / "test.db"
    with TestClient(create_app(f"sqlite:///{db_path}"), raise_server_exceptions=False) as c:
        yield c


def counts(client):
    with client.app.state.factory() as session:
        return [session.scalar(select(func.count()).select_from(m)) for m in (AuditRecord, HandoffEvent, OnboardingCase, Outbox, CaseAccess)]


def test_F_027_AC_01_policy_and_contract():
    policy = data_policy.load_policy()
    assert all(rule.tier and rule.retention and rule.deletion for rule in policy.fields.values())
    assert set(HireConfirmedEvent.model_fields) == policy.purposes["handoff_storage"]
    assert {k for k, v in policy.fields.items() if v.tier == "RESTRICTED"} == {"candidate_id", "employee_id", "leader_id", "buddy_id"}
    assert not policy.forbidden.intersection(policy.fields)


@pytest.mark.parametrize("mutation", ["tier", "retention", "deletion", "overlap", "unknown", "restricted", "search_index", "model_context", "missing_handoff_storage", "missing_api_case_view", "missing_log", "missing_search_index", "missing_model_context", "field_not_dict", "json", "missing"])
def test_F_027_AC_01_invalid_policy(tmp_path, mutation):
    raw = json.loads(data_policy.POLICY_PATH.read_text())
    path = tmp_path / "policy.json"
    if mutation == "tier": raw["fields"]["event_id"]["tier"] = MARKER
    if mutation == "retention": raw["fields"]["event_id"]["retention"] = MARKER
    if mutation == "deletion": raw["fields"]["event_id"]["deletion"] = MARKER
    if mutation == "overlap": raw["forbidden"].append("event_id")
    if mutation == "unknown": raw["purposes"]["log"].append(MARKER)
    if mutation == "restricted": raw["purposes"]["log"].append("candidate_id")
    if mutation in ("search_index", "model_context"): raw["purposes"][mutation].append("candidate_id")
    if mutation.startswith("missing_"): del raw["purposes"][mutation.removeprefix("missing_")]
    if mutation == "field_not_dict": raw["fields"]["event_id"] = MARKER
    if mutation != "missing": path.write_text("{" if mutation == "json" else json.dumps(raw))
    with pytest.raises(data_policy.PolicyError, match="^invalid data policy$"):
        data_policy.load_policy(path)


def test_F_027_AC_01_startup_fails(tmp_path, monkeypatch):
    path = tmp_path / "broken.json"
    path.write_text(MARKER)
    monkeypatch.setattr(data_policy, "POLICY_PATH", path)
    with pytest.raises(data_policy.PolicyError, match="^invalid data policy$"):
        create_app()


def test_F_027_AC_02_projection(payload):
    policy = data_policy.load_policy()
    original = payload.copy()
    assert data_policy.project(policy, payload, "handoff_storage") == payload == original
    record = {**payload, "case_id": "case-1"}
    for purpose in ("model_context", "search_index"):
        result = data_policy.project(policy, record, purpose)
        assert set(result) <= policy.purposes[purpose]
        assert not set(result) & {"candidate_id", "employee_id", "leader_id", "buddy_id"}
    for record, purpose in [({**payload, "salary": MARKER}, "log"), ({**payload, MARKER: MARKER}, "log"), (payload, MARKER)]:
        with pytest.raises(data_policy.PolicyError, match="^record not permitted for purpose$"):
            data_policy.project(policy, record, purpose)


def test_F_027_AC_02_rejection_storage_and_logs(client, payload, tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    before = counts(client)
    for key in data_policy.load_policy().forbidden:
        response = client.post("/api/hire-confirmations", json={**payload, key: MARKER}, headers=AUTH)
        assert response.status_code == 422 and key not in response.text and MARKER not in response.text
        assert counts(client) == before
    for key, value in [("team_id", MARKER + " 홍길동"), ("leader_id", "marker@example.com")]:
        response = client.post("/api/hire-confirmations", json={**payload, key: value}, headers=AUTH)
        assert response.status_code == 422 and value not in response.text
        assert counts(client) == before
    payload["buddy_id"] = "SYN-BUDDY-001"
    first = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    second = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    assert first.status_code == second.status_code == 200 and first.json()["id"] == second.json()["id"]
    assert client.post("/api/hire-confirmations", json={**payload, "event_id": str(uuid4())}, headers=AUTH).status_code == 409
    captured = capsys.readouterr()
    combined = caplog.text + captured.out + captured.err
    assert MARKER not in combined and "marker@example.com" not in combined
    for key in ("candidate_id", "employee_id", "leader_id", "buddy_id"):
        assert payload[key] not in combined
    assert MARKER.encode() not in (tmp_path / "test.db").read_bytes()
    with client.app.state.factory() as session:
        for table in ("handoff_event", "onboarding_case", "case_access", "outbox", "audit_record"):
            assert MARKER not in str(session.execute(text(f"SELECT * FROM {table}")).all())


def test_F_027_AC_02_case_views_use_policy(client, payload, monkeypatch):
    from hr_ops import api
    original_view = api.view
    def view_with_extra(session, case):
        return {**original_view(session, case), "team_id": "SYN-TEAM"}
    monkeypatch.setattr(api, "view", view_with_extra)
    case_id = client.post("/api/hire-confirmations", json=payload, headers=AUTH).json()["id"]
    for path in ("/api/cases", f"/api/cases/{case_id}"):
        response = client.get(path, headers=AUTH)
        assert response.status_code == 200
        result = response.json()
        assert "team_id" not in (result[0] if isinstance(result, list) else result)


def test_F_027_AC_02_internal_error(client, payload, monkeypatch, caplog, capsys):
    def fail(*args):
        raise RuntimeError(MARKER + URL_MARKER)
    monkeypatch.setattr("hr_ops.api.confirm", fail)
    caplog.set_level(logging.DEBUG)
    response = client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    with TestClient(client.app, raise_server_exceptions=True) as strict_client:
        strict_response = strict_client.post("/api/hire-confirmations", json=payload, headers=AUTH)
    captured = capsys.readouterr()
    assert response.status_code == 500 and response.json() == {"detail": "internal error"}
    assert strict_response.status_code == 500 and strict_response.json() == {"detail": "internal error"}
    for value in (MARKER, URL_MARKER):
        assert value not in response.text + strict_response.text + caplog.text + captured.out + captured.err
