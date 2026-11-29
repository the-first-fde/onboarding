from datetime import date
from hr_ops.tasks import Applicability, ReviewReason, TaskSpec, TaskStatus, initial_state, is_allowed


def test_F_003_AC_02_initial_states():
    assert initial_state(TaskSpec('a', 'v', Applicability.UNKNOWN, None)) == (TaskStatus.NEEDS_REVIEW, ReviewReason.CONDITION_UNKNOWN)
    assert initial_state(TaskSpec('b', 'v', Applicability.APPLIES, None)) == (TaskStatus.NEEDS_REVIEW, ReviewReason.DUE_RULE_UNKNOWN)
    assert initial_state(TaskSpec('c', 'v', Applicability.NOT_APPLICABLE, None)) is None
    assert initial_state(TaskSpec('d', 'v', Applicability.APPLIES, date(2026, 1, 1))) == (TaskStatus.PENDING, None)


def test_F_003_AC_01_transition_matrix():
    S = TaskStatus
    allowed_base = {
        (S.PENDING, S.IN_PROGRESS, True),
        (S.PENDING, S.IN_PROGRESS, False),
        (S.PENDING, S.NEEDS_REVIEW, True),
        (S.PENDING, S.NEEDS_REVIEW, False),
        (S.PENDING, S.BLOCKED, True),
        (S.PENDING, S.BLOCKED, False),
        (S.IN_PROGRESS, S.NEEDS_REVIEW, True),
        (S.IN_PROGRESS, S.NEEDS_REVIEW, False),
        (S.IN_PROGRESS, S.BLOCKED, True),
        (S.IN_PROGRESS, S.BLOCKED, False),
        (S.EVIDENCE_FOUND, S.NEEDS_REVIEW, True),
        (S.EVIDENCE_FOUND, S.NEEDS_REVIEW, False),
        (S.EVIDENCE_FOUND, S.BLOCKED, True),
        (S.EVIDENCE_FOUND, S.BLOCKED, False),
        (S.COMPLETED, S.NEEDS_REVIEW, True),
        (S.COMPLETED, S.NEEDS_REVIEW, False),
        (S.NEEDS_REVIEW, S.BLOCKED, True),
        (S.NEEDS_REVIEW, S.BLOCKED, False),
        (S.BLOCKED, S.NEEDS_REVIEW, True),
        (S.BLOCKED, S.NEEDS_REVIEW, False),
        (S.IN_PROGRESS, S.EVIDENCE_FOUND, False),
        (S.EVIDENCE_FOUND, S.COMPLETED, False),
    }
    returns = {
        None: {(S.NEEDS_REVIEW, S.PENDING, True), (S.BLOCKED, S.PENDING, True)},
        S.PENDING: {(S.NEEDS_REVIEW, S.PENDING, True), (S.BLOCKED, S.PENDING, True)},
        S.IN_PROGRESS: {(S.NEEDS_REVIEW, S.IN_PROGRESS, True), (S.BLOCKED, S.IN_PROGRESS, True)},
        S.EVIDENCE_FOUND: {(S.NEEDS_REVIEW, S.EVIDENCE_FOUND, True), (S.BLOCKED, S.EVIDENCE_FOUND, True)},
        S.COMPLETED: set(), S.NEEDS_REVIEW: set(), S.BLOCKED: set(),
    }
    for hold_from in (None, *S):
        for frm in S:
            for to in S:
                for human in (True, False):
                    expected = (frm, to, human) in allowed_base | returns[hold_from]
                    assert is_allowed(frm, to, human=human, hold_from=hold_from) == expected


def test_F_003_AC_02_creation_idempotence_and_uniqueness(tmp_path):
    from datetime import datetime, timezone
    import pytest
    from sqlalchemy.exc import IntegrityError
    from hr_ops.persistence import Base, database, HandoffEvent, OnboardingCase, TaskInstance
    from hr_ops.tasks import create_tasks
    engine, factory = database(f'sqlite:///{tmp_path / "engine.db"}')
    Base.metadata.create_all(engine)
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    specs = [TaskSpec('a','v',Applicability.APPLIES,None), TaskSpec('b','v',Applicability.UNKNOWN,None), TaskSpec('c','v',Applicability.NOT_APPLICABLE,None), TaskSpec('d','v',Applicability.APPLIES,date(2026,1,1))]
    with factory.begin() as s:
        s.add(HandoffEvent(id='e',tenant_id='t',payload_hash='h',payload={}))
        s.flush()
        s.add(OnboardingCase(id='c',tenant_id='t',candidate_id='c',employee_id='e',event_id='e'))
        s.flush()
        first=create_tasks(s,tenant_id='t',case_id='c',specs=specs,now=now)
        assert len(first)==3
        assert [x.id for x in first] == [x.id for x in create_tasks(s,tenant_id='t',case_id='c',specs=specs,now=now)]
        with pytest.raises(ValueError): create_tasks(s,tenant_id='t',case_id='c',specs=[specs[0],specs[0]],now=now)
    with pytest.raises(IntegrityError):
        with factory.begin() as s:
            s.add(TaskInstance(id='duplicate',tenant_id='t',case_id='c',template_id='a',policy_version='v',status='PENDING',updated_at=now))
            s.flush()
    engine.dispose()


def test_F_003_AC_01_hash_and_system_completion(tmp_path):
    import hashlib, json
    from datetime import datetime, timezone
    import pytest
    from sqlalchemy import select
    from hr_ops.persistence import Base, database, HandoffEvent, OnboardingCase, AuditRecord
    from hr_ops.tasks import create_tasks, transition, SYSTEM_ACTOR, TaskTransitionRecord, TransitionRejected
    engine, factory = database(f'sqlite:///{tmp_path / "hash.db"}')
    Base.metadata.create_all(engine)
    now=datetime(2026,1,1,tzinfo=timezone.utc)
    with factory.begin() as s:
        s.add(HandoffEvent(id='e',tenant_id='t',payload_hash='h',payload={})); s.flush()
        s.add(OnboardingCase(id='c',tenant_id='t',candidate_id='c',employee_id='e',event_id='e')); s.flush()
        task=create_tasks(s,tenant_id='t',case_id='c',specs=[TaskSpec('a','v',Applicability.APPLIES,date(2026,1,1))],now=now)[0]
        transition(s,tenant_id='t',task_id=task.id,from_status=TaskStatus.PENDING,to_status=TaskStatus.IN_PROGRESS,actor=SYSTEM_ACTOR,now=now)
        record=TaskTransitionRecord(tenant_id='t',case_id='c',task_id=task.id,template_id='a',policy_version='v',from_status=TaskStatus.PENDING,to_status=TaskStatus.IN_PROGRESS,review_reason=None,completed_at=None,actor='system',actor_role='SYSTEM',occurred_at=now)
        assert s.scalar(select(AuditRecord)).payload_hash == hashlib.sha256(json.dumps(record.model_dump(mode='json'),sort_keys=True).encode()).hexdigest()
        transition(s,tenant_id='t',task_id=task.id,from_status=TaskStatus.IN_PROGRESS,to_status=TaskStatus.EVIDENCE_FOUND,actor=SYSTEM_ACTOR,now=now)
        with pytest.raises(TransitionRejected): transition(s,tenant_id='t',task_id=task.id,from_status=TaskStatus.EVIDENCE_FOUND,to_status=TaskStatus.COMPLETED,actor=SYSTEM_ACTOR,now=now)
        transition(s,tenant_id='t',task_id=task.id,from_status=TaskStatus.EVIDENCE_FOUND,to_status=TaskStatus.COMPLETED,actor=SYSTEM_ACTOR,now=now,completed_at=now)
    engine.dispose()


def test_F_003_AC_01_hold_chain_and_null_due(tmp_path):
    from datetime import datetime, timezone
    import pytest
    from hr_ops.persistence import Base, database, HandoffEvent, OnboardingCase
    from hr_ops.tasks import Actor, create_tasks, transition, TransitionRejected
    engine, factory = database(f'sqlite:///{tmp_path / "hold.db"}')
    Base.metadata.create_all(engine)
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    actor = Actor('hr', 'HR')
    with factory.begin() as s:
        s.add(HandoffEvent(id='e', tenant_id='t', payload_hash='h', payload={})); s.flush()
        s.add(OnboardingCase(id='c', tenant_id='t', candidate_id='c', employee_id='e', event_id='e')); s.flush()
        tasks = create_tasks(s, tenant_id='t', case_id='c', specs=[TaskSpec('a','v',Applicability.APPLIES,date(2026,1,1)), TaskSpec('b','v',Applicability.APPLIES,None)], now=now)
        task, unknown = tasks
        def move(item, frm, to):
            return transition(s, tenant_id='t', task_id=item.id, from_status=frm, to_status=to, actor=actor, now=now)
        for frm,to in [('PENDING','IN_PROGRESS'), ('IN_PROGRESS','NEEDS_REVIEW'), ('NEEDS_REVIEW','BLOCKED'), ('BLOCKED','NEEDS_REVIEW')]:
            move(task, frm, to)
        assert task.hold_from_status == 'IN_PROGRESS'
        move(task, 'NEEDS_REVIEW', 'IN_PROGRESS')
        assert task.hold_from_status is None
        move(unknown, 'NEEDS_REVIEW', 'BLOCKED')
        with pytest.raises(TransitionRejected): move(unknown, 'BLOCKED', 'PENDING')
        move(unknown, 'BLOCKED', 'NEEDS_REVIEW')
        with pytest.raises(TransitionRejected): move(unknown, 'NEEDS_REVIEW', 'PENDING')
        assert unknown.status == 'NEEDS_REVIEW'
    engine.dispose()
