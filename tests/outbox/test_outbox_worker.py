import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, select
from sqlalchemy.exc import IntegrityError

from hr_ops.api import create_app
from hr_ops.persistence import (
    AuditRecord, Base, CaseAccess, HandoffEvent, MockReceipt,
    OnboardingCase, Outbox, database,
)
from hr_ops.worker import backoff_seconds, claim, complete, fail, tick

ROOT = Path(__file__).resolve().parents[2]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def factory(tmp_path):
    engine, factory = database(f'sqlite:///{tmp_path / "worker.db"}')
    Base.metadata.create_all(engine)
    with factory.begin() as session:
        session.add(HandoffEvent(id='event', tenant_id='tenant', payload_hash='hash', payload={}))
        session.flush()
        session.add(OnboardingCase(id='case', tenant_id='tenant', candidate_id='candidate',
                                   employee_id='employee', event_id='event', tasks=[]))
        session.flush()
        session.add(Outbox(id='outbox', tenant_id='tenant', case_id='case', action_type='mock',
                           idempotency_key='case:mock', created_at=T0))
    yield factory
    engine.dispose()


def receipt_count(session):
    return session.scalar(select(func.count()).select_from(MockReceipt))


@pytest.mark.parametrize('table', ['handoff_event', 'onboarding_case', 'outbox', 'audit_record', 'case_access'])
def test_F_028_AC_01_handoff_insert_failure_is_atomic(tmp_path, monkeypatch, table):
    monkeypatch.delenv('DEMO_PRINCIPALS', raising=False)
    monkeypatch.setenv('DEMO_HR_TOKEN', 'synthetic-test-only')
    monkeypatch.setenv('ADAPTER_MODE', 'mock')
    payload = json.loads((ROOT / 'data/fixtures/hire-confirmed.json').read_text())
    payload['buddy_id'] = 'synthetic-buddy'
    headers = {'Authorization': 'Bearer synthetic-test-only'}
    with TestClient(create_app(f'sqlite:///{tmp_path / "handoff.db"}')) as client:
        factory = client.app.state.factory
        engine = factory.kw['bind']

        def reject(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith(f'INSERT INTO {table} '):
                raise RuntimeError('synthetic insert failure')

        event.listen(engine, 'before_cursor_execute', reject)
        try:
            response = client.post('/api/hire-confirmations', json=payload, headers=headers)
            assert response.status_code == 500
            assert response.json() == {'detail': 'internal error'}
            with factory() as session:
                for model in (HandoffEvent, OnboardingCase, Outbox, AuditRecord, CaseAccess):
                    assert session.scalar(select(func.count()).select_from(model)) == 0
        finally:
            event.remove(engine, 'before_cursor_execute', reject)
        assert client.post('/api/hire-confirmations', json=payload, headers=headers).status_code == 200
        with factory() as session:
            for model, expected in ((HandoffEvent, 1), (OnboardingCase, 1), (Outbox, 1),
                                    (AuditRecord, 1), (CaseAccess, 2)):
                assert session.scalar(select(func.count()).select_from(model)) == expected
            item = session.scalar(select(Outbox))
            assert item.action_type == 'mock-preparation-request'
            assert item.idempotency_key == f'{item.case_id}:{item.action_type}'
            assert item.created_at is not None and item.approval_id is None


def test_F_028_AC_01_receipt_failure_rolls_back_and_retries(factory):
    engine = factory.kw['bind']

    def reject(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith('INSERT INTO mock_receipt'):
            raise RuntimeError('synthetic secret marker')

    event.listen(engine, 'before_cursor_execute', reject)
    try:
        assert tick(factory, now=T0) == 0
    finally:
        event.remove(engine, 'before_cursor_execute', reject)
    with factory() as session:
        item = session.get(Outbox, 'outbox')
        assert (item.status, item.attempts, item.last_error) == ('failed', 1, 'RuntimeError')
        assert item.next_attempt_at.replace(tzinfo=timezone.utc) == T0 + timedelta(seconds=2)
        assert item.lease_until is None
        assert receipt_count(session) == 0
    assert tick(factory, now=T0 + timedelta(seconds=1)) == 0
    assert tick(factory, now=T0 + timedelta(seconds=2)) == 1
    with factory() as session:
        assert receipt_count(session) == 1
        assert session.get(Outbox, 'outbox').status == 'succeeded'


def test_F_028_AC_02_duplicate_and_restart(factory):
    assert tick(factory, now=T0) == 1
    assert tick(factory, now=T0) == 0
    engine, restarted = database(str(factory.kw['bind'].url))
    try:
        assert tick(restarted, now=T0) == 0
        with restarted() as session:
            item = session.get(Outbox, 'outbox')
            assert (item.status, item.attempts, item.lease_until) == ('succeeded', 1, None)
            assert receipt_count(session) == 1
    finally:
        engine.dispose()


def test_F_028_AC_02_crash_and_lease_expiry(factory):
    assert len(claim(factory, T0, 1)) == 1
    with factory() as session:
        item = session.get(Outbox, 'outbox')
        assert (item.status, item.attempts) == ('processing', 1)
        assert item.lease_until.replace(tzinfo=timezone.utc) == T0 + timedelta(seconds=60)
    assert tick(factory, now=T0 + timedelta(seconds=10)) == 0
    assert tick(factory, now=T0 + timedelta(seconds=60)) == 0
    assert tick(factory, now=T0 + timedelta(seconds=61)) == 1
    with factory() as session:
        assert session.get(Outbox, 'outbox').attempts == 2
        assert receipt_count(session) == 1


def test_F_028_AC_02_five_crashes_exhaust_lease_retries(factory):
    now = T0
    for attempt in range(1, 6):
        claims = claim(factory, now, 1)
        assert len(claims) == 1
        assert claims[0].attempts == attempt
        # Simulate a crash after the claim commits, without complete or fail.
        now += timedelta(seconds=61)

    assert claim(factory, now, 1) == []
    with factory() as session:
        item = session.get(Outbox, 'outbox')
        assert (item.status, item.attempts, item.last_error, item.lease_until) == (
            'dead', 5, 'LeaseExpired', None,
        )
        assert receipt_count(session) == 0
    assert tick(factory, now=now) == 0
    assert tick(factory, now=now + timedelta(days=1)) == 0
    with factory() as session:
        assert session.get(Outbox, 'outbox').status == 'dead'
        assert session.get(Outbox, 'outbox').attempts == 5
        assert receipt_count(session) == 0


@pytest.mark.parametrize('finish_new', [False, True])
def test_F_028_AC_02_stale_worker_is_fenced(factory, finish_new):
    a = claim(factory, T0, 1)[0]
    b = claim(factory, T0 + timedelta(seconds=61), 1)[0]
    if finish_new:
        assert complete(factory, b, T0 + timedelta(seconds=61))
    assert not complete(factory, a, T0 + timedelta(seconds=62))
    fail(factory, a, T0 + timedelta(seconds=62), 'StaleError')
    with factory() as session:
        item = session.get(Outbox, 'outbox')
        assert item.status == ('succeeded' if finish_new else 'processing')
        assert item.attempts == 2 and item.last_error is None
        assert receipt_count(session) == int(finish_new)
    if not finish_new:
        assert complete(factory, b, T0 + timedelta(seconds=63))


def test_F_028_AC_02_backoff_and_dead(factory, monkeypatch):
    import hr_ops.worker as worker

    def reject(*args):
        raise ValueError('synthetic secret marker')

    monkeypatch.setattr(worker, 'deliver_mock', reject)
    now = T0
    for attempt in range(1, 6):
        assert tick(factory, now=now) == 0
        with factory() as session:
            item = session.get(Outbox, 'outbox')
            assert (item.attempts, item.last_error, item.lease_until) == (attempt, 'ValueError', None)
            assert item.status == ('dead' if attempt == 5 else 'failed')
            assert receipt_count(session) == 0
            if attempt < 5:
                assert item.next_attempt_at.replace(tzinfo=timezone.utc) == now + timedelta(seconds=2 ** attempt)
            else:
                assert item.next_attempt_at is None
        if attempt < 5:
            assert tick(factory, now=now + timedelta(seconds=2 ** attempt - 1)) == 0
        now += timedelta(seconds=2 ** attempt)
    assert tick(factory, now=now + timedelta(days=1)) == 0
    with factory.kw['bind'].connect() as connection:
        saved = connection.exec_driver_sql('SELECT * FROM outbox').all()
        assert 'synthetic secret marker' not in repr(saved)
    assert [backoff_seconds(n) for n in (1, 2, 5, 9, 10)] == [2, 4, 32, 300, 300]


def test_F_028_AC_02_receiver_idempotency(factory):
    item = claim(factory, T0, 1)[0]
    with factory.begin() as session:
        session.add(MockReceipt(outbox_id=item.outbox_id, idempotency_key=item.idempotency_key))
    assert complete(factory, item, T0)
    with factory() as session:
        assert receipt_count(session) == 1
        assert session.get(Outbox, 'outbox').status == 'succeeded'


def test_F_028_AC_02_unique_key_and_multiple_actions(factory):
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(Outbox(id='duplicate', tenant_id='tenant', case_id='case', action_type='mock',
                           idempotency_key='case:mock', created_at=T0))
    with factory.begin() as session:
        session.add(Outbox(id='another', tenant_id='tenant', case_id='case', action_type='other',
                           idempotency_key='case:other', created_at=T0))
    assert tick(factory, now=T0, limit=1) == 1
    assert tick(factory, now=T0, limit=1) == 1
    assert tick(factory, now=T0) == 0
    with factory.begin() as session:
        session.execute(delete(MockReceipt))
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.add(MockReceipt(outbox_id='outbox', idempotency_key='same'))
        session.add(MockReceipt(outbox_id='another', idempotency_key='same'))


def test_F_028_AC_02_real_adapter_rejected_before_sql(factory):
    queries = []
    engine = factory.kw['bind']

    def capture(*args):
        queries.append(1)

    event.listen(engine, 'before_cursor_execute', capture)
    try:
        with pytest.raises(RuntimeError):
            tick(factory, 'notion', now=T0)
        assert queries == []
    finally:
        event.remove(engine, 'before_cursor_execute', capture)


@pytest.mark.parametrize('named_unique', [False, True])
def test_F_028_AC_02_migration_backfill_roundtrip_and_metadata(tmp_path, named_unique):
    db = tmp_path / 'migration.db'
    env = {**os.environ, 'DATABASE_URL': f'sqlite:///{db}', 'PYTHONPATH': str(ROOT / 'apps/backend')}

    def migrate(*args):
        result = subprocess.run([sys.executable, '-m', 'alembic', '-c', str(ROOT / 'alembic.ini'), *args],
                                cwd=ROOT, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr

    migrate('upgrade', '0002')
    with sqlite3.connect(db) as conn:
        if named_unique:
            conn.execute('CREATE TABLE outbox_new (id VARCHAR(36) NOT NULL PRIMARY KEY, case_id VARCHAR(36) NOT NULL REFERENCES onboarding_case(id), action VARCHAR(80) NOT NULL, status VARCHAR(20) NOT NULL, tenant_id VARCHAR(80) NOT NULL, CONSTRAINT outbox_case_id_key UNIQUE (case_id))')
            conn.execute('DROP TABLE outbox')
            conn.execute('ALTER TABLE outbox_new RENAME TO outbox')
        conn.execute("INSERT INTO handoff_event VALUES ('e', 'hash', '{}', 'tenant-demo')")
        conn.execute("INSERT INTO onboarding_case VALUES ('c', 'candidate', 'employee', 'e', '[]', 'tenant-demo')")
        conn.execute("INSERT INTO outbox VALUES ('o', 'c', 'action', 'succeeded', 'tenant-demo')")
        conn.execute("INSERT INTO mock_receipt VALUES ('o', 'mock-recorded-no-external-write')")
    for _ in range(2):
        migrate('upgrade', 'head')
        with sqlite3.connect(db) as conn:
            assert conn.execute('SELECT version_num FROM alembic_version').fetchone() == ('0003',)
            assert conn.execute('SELECT action_type, idempotency_key, attempts, approval_id, created_at FROM outbox').fetchone()[:4] == ('action', 'c:action', 0, None)
            assert conn.execute('SELECT created_at FROM outbox').fetchone()[0] is not None
            assert conn.execute('SELECT idempotency_key FROM mock_receipt').fetchone() == ('c:action',)
        migrate('check')
        migrate('downgrade', '0002')
        with sqlite3.connect(db) as conn:
            assert conn.execute('SELECT action, status FROM outbox').fetchone() == ('action', 'succeeded')
            assert {row[1] for row in conn.execute('PRAGMA table_info(outbox)')} == {'id', 'case_id', 'action', 'status', 'tenant_id'}
            assert {row[1] for row in conn.execute('PRAGMA table_info(mock_receipt)')} == {'outbox_id', 'result'}
    migrate('upgrade', 'head')
