import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import event, select

from hr_ops.persistence import Base, HandoffEvent, OnboardingCase, Outbox, database
from hr_ops.worker import claim


def test_F_028_AC_02_postgres_skip_locked():
    url = os.environ.get('F028_POSTGRES_URL')
    if not url:
        pytest.skip('F028_POSTGRES_URL absent: PostgreSQL locking NOT RUN')
    engine, factory = database(url)

    @event.listens_for(engine, 'connect')
    def set_timeout(connection, record):
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout = '2s'")
        connection.commit()

    schema = 'f028_' + uuid4().hex
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA {schema}')
        isolated = engine.execution_options(schema_translate_map={None: schema})
        factory.configure(bind=isolated)
        Base.metadata.create_all(isolated)
        with factory.begin() as session:
            session.add(HandoffEvent(id='e', tenant_id='synthetic', payload_hash='hash', payload={}))
            session.flush()
            session.add(OnboardingCase(id='c', tenant_id='synthetic', candidate_id='candidate', employee_id='employee', event_id='e', tasks=[]))
            session.flush()
            session.add(Outbox(id='o', tenant_id='synthetic', case_id='c', action_type='mock', idempotency_key='c:mock', created_at=now))
        with factory.begin() as session:
            session.scalar(select(Outbox).where(Outbox.id == 'o').with_for_update())
            assert claim(factory, now, 1) == []
        assert len(claim(factory, now, 1)) == 1
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA IF EXISTS {schema} CASCADE')
        engine.dispose()
