from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from hr_ops.persistence import Base, CanonicalEvent, SourceEvent, SourceEventAlias, SourceIdentity, HandoffEvent, OnboardingCase, Outbox
from hr_ops.source_events import SourceObservation, SourceEventConflict, normalize_observation

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def session():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        yield db
    engine.dispose()


def obs(system='ATS', event='EV-1', subject='SUB-1', **kwargs):
    return SourceObservation(schema_version='1', source_system=system, source_event_id=event,
        event_type='APPLICATION_SUBMITTED', subject_source_id=subject, occurred_at=NOW,
        observed_at=NOW, source_ref='REF-1', **kwargs)


def key(system, source_id):
    return {'source_system': system, 'source_id': source_id}


def counts(session):
    return tuple(session.scalar(select(func.count()).select_from(model)) for model in
        (SourceIdentity, CanonicalEvent, SourceEvent, SourceEventAlias))


def test_F_023_AC_01_replay_and_conflict(session):
    first = normalize_observation(session, 'T-1', obs())
    before = counts(session)
    duplicate = normalize_observation(session, 'T-1', obs())
    assert duplicate.duplicate and duplicate.source_event_id == first.source_event_id
    assert counts(session) == before
    with pytest.raises(SourceEventConflict, match='^SOURCE_EVENT_CONFLICT$'):
        normalize_observation(session, 'T-1', obs().model_copy(update={'occurred_at': None}))
    assert counts(session) == before


def test_F_023_AC_01_late_replay_preserves_first_observation(session):
    first = normalize_observation(session, 'T-1', obs())
    before = counts(session)
    later = obs().model_copy(update={'observed_at': NOW + timedelta(days=1)})
    duplicate = normalize_observation(session, 'T-1', later)
    session.expire_all()
    saved = session.get(SourceEvent, first.source_event_id)
    assert duplicate.duplicate and duplicate.source_event_id == first.source_event_id
    assert duplicate.canonical_event_id == first.canonical_event_id
    assert counts(session) == before
    assert saved.observed_at.replace(tzinfo=timezone.utc) == NOW


@pytest.mark.parametrize('reverse', [False, True])
def test_F_023_AC_01_explicit_links_both_orders(session, reverse):
    a = obs()
    b = obs('NOTION', 'EV-2', 'SUB-2', subject_links=(key('ATS', 'SUB-1'),), same_as=(key('ATS', 'EV-1'),))
    results = [normalize_observation(session, 'T-1', item) for item in ([b, a] if reverse else [a, b])]
    assert results[0].canonical_subject_id == results[1].canonical_subject_id
    assert results[0].canonical_event_id == results[1].canonical_event_id
    assert all(r.status == 'NORMALIZED' for r in results)
    assert counts(session)[:3] == (2, 1, 2)


def test_F_023_AC_01_identity_conflict_does_not_merge_or_alias(session):
    first = normalize_observation(session, 'T-1', obs())
    normalize_observation(session, 'T-1', obs('NOTION', 'EV-2', 'SUB-2'))
    before = counts(session)
    result = normalize_observation(session, 'T-1', obs('MAIL', 'EV-3', 'SUB-3',
        subject_links=(key('ATS', 'SUB-1'), key('NOTION', 'SUB-2')),
        same_as=(key('ATS', 'EV-1'), key('MOCK', 'EV-4'))))
    assert result.review_reason == 'IDENTITY_CONFLICT' and result.status == 'NEEDS_REVIEW'
    assert result.canonical_event_id != first.canonical_event_id
    assert session.get(CanonicalEvent, first.canonical_event_id).status == 'NORMALIZED'
    assert counts(session) == (before[0] + 1, before[1] + 1, before[2] + 1, before[3])


def test_F_023_AC_01_mismatch_and_possible_duplicate(session):
    first = normalize_observation(session, 'T-1', obs())
    linked = (key('ATS', 'SUB-1'),)
    mismatch = normalize_observation(session, 'T-1', obs('NOTION', 'EV-2', 'SUB-2', subject_links=linked,
        same_as=(key('ATS', 'EV-1'),)).model_copy(update={'event_type': 'OFFER_REPLY_RECEIVED'}))
    assert mismatch.review_reason == 'LINK_MISMATCH'
    duplicate = normalize_observation(session, 'T-1', obs('MAIL', 'EV-3', 'SUB-3', subject_links=linked))
    assert duplicate.review_reason == 'POSSIBLE_DUPLICATE'


def test_F_023_AC_01_same_channel_distinct_events(session):
    first = normalize_observation(session, 'T-1', obs())
    same_channel = normalize_observation(session, 'T-1', obs('ATS', 'EV-4'))
    assert same_channel.status == 'NORMALIZED' and same_channel.canonical_event_id != first.canonical_event_id


def test_F_023_AC_02_portal_and_final_notification(session):
    item = obs('NOTION', channel_ref='PORTAL-A').model_copy(update={'event_type': 'FINAL_RESULT_NOTIFIED'})
    result = normalize_observation(session, 'T-1', item)
    event = session.get(SourceEvent, result.source_event_id)
    assert result.status == 'NORMALIZED' and result.review_reason is None
    assert (event.source_system, event.source_ref, event.channel_ref) == ('NOTION', 'REF-1', 'PORTAL-A')
    assert event.occurred_at.replace(tzinfo=timezone.utc) == NOW and event.observed_at.replace(tzinfo=timezone.utc) == NOW
    assert all(session.scalar(select(func.count()).select_from(m)) == 0 for m in (HandoffEvent, OnboardingCase, Outbox))


@pytest.mark.parametrize('change', [
    {'salary': 'SECRET-MARKER'}, {'name': 'SECRET-MARKER'}, {'unknown': 'SECRET-MARKER'},
    {'source_ref': 'SECRET-MARKER!'}, {'event_type': 'HIRE_CONFIRMED'},
    {'observed_at': datetime(2026, 1, 1)},
    {'subject_links': (key('ATS', 'SUB-1'),)},
    {'same_as': tuple(key('MAIL', f'E-{i}') for i in range(11))},
    {'subject_links': (key('MAIL', 'S-1'), key('MAIL', 'S-1'))},
])
def test_F_023_AC_03_invalid_contract(session, caplog, change):
    data = obs().model_dump()
    data.update(change)
    with pytest.raises(ValidationError) as error:
        SourceObservation(**data)
    assert 'SECRET-MARKER' not in str(error.value) and 'SECRET-MARKER' not in caplog.text
    assert counts(session) == (0, 0, 0, 0)


def test_F_023_AC_03_tenant_isolation(session):
    a = normalize_observation(session, 'T-1', obs())
    b = normalize_observation(session, 'T-2', obs())
    assert a.canonical_subject_id != b.canonical_subject_id and a.canonical_event_id != b.canonical_event_id
    assert normalize_observation(session, 'T-1', obs()).duplicate
    assert counts(session)[:3] == (2, 2, 2)


def test_F_023_AC_03_rollback(session, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('failure')
    monkeypatch.setattr(session, 'flush', fail)
    with pytest.raises(RuntimeError):
        normalize_observation(session, 'T-1', obs())
    monkeypatch.undo()
    assert counts(session) == (0, 0, 0, 0)


def test_F_023_AC_03_concurrent_replay(tmp_path, monkeypatch):
    engine = create_engine(f'sqlite:///{tmp_path / "race.db"}')
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as winner, Session(engine, expire_on_commit=False) as loser:
        import hr_ops.source_events as module
        original_find = module._find_existing
        calls = 0
        def race(db, tenant, observation, payload_hash):
            nonlocal calls
            calls += 1
            if db is loser and calls == 1:
                normalize_observation(winner, tenant, observation)
                return None
            return original_find(db, tenant, observation, payload_hash)
        monkeypatch.setattr(module, '_find_existing', race)
        result = normalize_observation(loser, 'T-1', obs())
        assert result.duplicate
        assert counts(loser)[:3] == (1, 1, 1)
    engine.dispose()
