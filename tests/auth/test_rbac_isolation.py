import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select, func
from hr_ops.api import create_app
from hr_ops.persistence import OnboardingCase, HandoffEvent, Outbox, AuditRecord, CaseAccess

@pytest.fixture
def setup(tmp_path, monkeypatch):
    payload = json.loads((Path(__file__).resolve().parents[2] / 'data/fixtures/hire-confirmed.json').read_text())
    principals = [dict(token='synthetic-'+name, subject_id=subject, role=role, tenant_id=tenant) for name, subject, role, tenant in [
        ('a','hr-a','HR','tenant-a'), ('b','hr-b','HR','tenant-b'),
        ('leader',payload['leader_id'],'LEADER','tenant-a'), ('other','other','LEADER','tenant-a'),
        ('buddy','buddy-1','BUDDY','tenant-a')]]
    monkeypatch.setenv('DEMO_PRINCIPALS', json.dumps(principals))
    with TestClient(create_app(f'sqlite:///{tmp_path / "test.db"}')) as client:
        yield client, payload

def auth(name):
    return {'Authorization': 'Bearer synthetic-'+name}

def counts(client):
    with client.app.state.factory() as session:
        return tuple(session.scalar(select(func.count()).select_from(model)) for model in (HandoffEvent, OnboardingCase, Outbox, AuditRecord, CaseAccess))

def test_F_022_AC_01_isolation_and_replay(setup):
    client, payload = setup
    payload['buddy_id'] = 'buddy-1'
    case = client.post('/api/hire-confirmations', json=payload, headers=auth('a')).json()
    for name in ('b', 'other'):
        response = client.get('/api/cases/'+case['id'], headers=auth(name))
        assert response.status_code == 404 and case['id'] not in response.text and payload['candidate_id'] not in response.text
        assert client.get('/api/cases', headers=auth(name)).json() == []
    for name in ('leader', 'buddy'):
        assert client.get('/api/cases/'+case['id'], headers=auth(name)).status_code == 200
        assert len(client.get('/api/cases', headers=auth(name)).json()) == 1
    before = counts(client)
    assert before == (1, 1, 1, 1, 2)
    assert client.post('/api/hire-confirmations', json=payload, headers=auth('a')).json()['id'] == case['id']
    assert counts(client) == before
    response = client.post('/api/hire-confirmations', json=payload, headers=auth('b'))
    assert response.status_code == 409 and case['id'] not in response.text
    assert counts(client) == before
    from uuid import uuid4
    response = client.post('/api/hire-confirmations', json={**payload, 'event_id': str(uuid4())}, headers=auth('b'))
    assert response.status_code == 409 and case['id'] not in response.text
    assert counts(client) == before
    for name, expected in (('leader', True), ('other', False)):
        headers = {**auth(name), 'X-Role': 'HR'}
        listing = client.get('/api/cases?role=HR', headers=headers)
        single = client.get('/api/cases/' + case['id'] + '?role=HR', headers=headers)
        assert listing.status_code == 200
        assert [item['id'] for item in listing.json()] == ([case['id']] if expected else [])
        assert single.status_code == (200 if expected else 404)

def test_F_022_AC_01_denied_without_sql(setup):
    client, payload = setup
    engine = client.app.state.factory.kw['bind']
    queries = []
    def capture(*args): queries.append(1)
    event.listen(engine, 'before_cursor_execute', capture)
    try:
        for headers in ({}, {'Authorization':'Bearer wrong'}, auth('leader'), auth('buddy')):
            assert client.post('/api/hire-confirmations', json=payload, headers=headers).status_code == 403
            assert client.post('/api/mock-worker/tick', headers=headers).status_code == 403
        for headers in ({}, {'Authorization': 'Bearer wrong'}):
            assert client.get('/api/cases', headers=headers).status_code == 403
            assert client.get('/api/cases/arbitrary-id', headers=headers).status_code == 403
        assert not queries
    finally:
        event.remove(engine, 'before_cursor_execute', capture)

def test_F_022_AC_02_claims_and_audit(setup):
    from hr_ops.persistence import AuditRecord, HandoffEvent, Outbox
    client, payload = setup
    headers = {**auth('leader'), 'X-Role':'HR'}
    assert client.post('/api/hire-confirmations?role=HR', json={**payload, 'hr_approved': True}, headers=headers).status_code in (403, 422)
    assert client.post('/api/hire-confirmations?role=HR', json={**payload, 'actor': 'hr'}, headers=headers).status_code in (403, 422)
    with client.app.state.factory() as s:
        assert s.scalar(select(func.count()).select_from(OnboardingCase)) == 0
    assert client.post('/api/hire-confirmations?role=HR', json=payload, headers=headers).status_code == 403
    assert client.post('/api/hire-confirmations', json=payload, headers=auth('a')).status_code == 200
    with client.app.state.factory() as s:
        audit = s.scalar(select(AuditRecord))
        assert (audit.actor, audit.actor_role) == ('hr-a', 'HR')
        for model in (AuditRecord, HandoffEvent, Outbox, OnboardingCase):
            assert s.scalar(select(model)).tenant_id == 'tenant-a'

def test_F_022_AC_01_invalid_configuration():
    from hr_ops.auth import load_principals
    for value in ('[]', 'invalid synthetic-secret', '[{"token":"synthetic-secret","subject_id":"x","role":"INVALID","tenant_id":"x"}]', '[{"token":"synthetic-secret","subject_id":"x","role":"HR","tenant_id":"x"},{"token":"synthetic-secret","subject_id":"x","role":"HR","tenant_id":"x"}]'):
        with pytest.raises(ValueError, match='invalid DEMO_PRINCIPALS') as exc:
            load_principals({'DEMO_PRINCIPALS': value})
        assert 'synthetic-secret' not in str(exc.value)

def test_F_022_AC_01_no_buddy_assignment(setup):
    from hr_ops.persistence import CaseAccess
    client, payload = setup
    assert client.post('/api/hire-confirmations', json=payload, headers=auth('a')).status_code == 200
    assert client.get('/api/cases', headers=auth('buddy')).json() == []
    with client.app.state.factory() as s:
        assert s.scalar(select(func.count()).select_from(CaseAccess).where(CaseAccess.role == 'BUDDY')) == 0
        assert s.scalar(select(func.count()).select_from(CaseAccess)) == 1
    client.post('/api/hire-confirmations', json=payload, headers=auth('a'))
    client.post('/api/hire-confirmations', json=payload, headers=auth('b'))
    with client.app.state.factory() as s:
        assert s.scalar(select(func.count()).select_from(CaseAccess)) == 1

def test_F_022_AC_01_migration_backfill_and_roundtrip(tmp_path):
    import os
    import sqlite3
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[2]
    db = tmp_path / 'migration.db'
    env = {**os.environ, 'DATABASE_URL': f'sqlite:///{db}', 'PYTHONPATH': str(root / 'apps/backend')}
    def migrate(action, revision):
        result = subprocess.run([sys.executable, '-m', 'alembic', '-c', str(root / 'alembic.ini'), action, revision], cwd=root, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
    migrate('upgrade', '0001')
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO handoff_event VALUES ('e', 'hash', '{}')")
        conn.execute("INSERT INTO onboarding_case VALUES ('c', 'candidate', 'employee', 'e', '[]')")
        conn.execute("INSERT INTO outbox VALUES ('o', 'c', 'action', 'pending')")
        conn.execute("INSERT INTO audit_record VALUES ('a', 'c', 'actor', 'hash', 'time')")
    migrate('upgrade', 'head')
    with sqlite3.connect(db) as conn:
        for table in ('handoff_event', 'onboarding_case', 'outbox', 'audit_record'):
            assert conn.execute(f'SELECT tenant_id FROM {table}').fetchone() == ('tenant-demo',)
        assert conn.execute('SELECT actor_role FROM audit_record').fetchone() == ('HR',)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO onboarding_case (id, candidate_id, employee_id, event_id, tasks, tenant_id) VALUES ('c2', 'candidate', 'employee2', 'e2', '[]', 'tenant-demo')")
    migrate('downgrade', '0001')
    migrate('upgrade', 'head')
