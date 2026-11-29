import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from .persistence import TaskInstance, AuditRecord


class TaskStatus(str, Enum):
    PENDING = 'PENDING'
    IN_PROGRESS = 'IN_PROGRESS'
    EVIDENCE_FOUND = 'EVIDENCE_FOUND'
    COMPLETED = 'COMPLETED'
    NEEDS_REVIEW = 'NEEDS_REVIEW'
    BLOCKED = 'BLOCKED'


class ReviewReason(str, Enum):
    DUE_RULE_UNKNOWN = 'DUE_RULE_UNKNOWN'
    CONDITION_UNKNOWN = 'CONDITION_UNKNOWN'
    MANUAL = 'MANUAL'


class Applicability(str, Enum):
    APPLIES = 'APPLIES'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


@dataclass(frozen=True)
class TaskSpec:
    template_id: str
    policy_version: str
    applicability: Applicability
    due_on: date | None


@dataclass(frozen=True)
class Actor:
    subject_id: str
    role: str


SYSTEM_ACTOR = Actor('system', 'SYSTEM')


class TaskTransitionRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra='forbid')
    tenant_id: str
    case_id: str
    task_id: str
    template_id: str
    policy_version: str
    from_status: TaskStatus
    to_status: TaskStatus
    review_reason: ReviewReason | None
    completed_at: datetime | None
    actor: str
    actor_role: str
    occurred_at: datetime


class TaskNotFound(Exception): pass
class TransitionConflict(Exception): pass
class TransitionRejected(Exception): pass


def initial_state(spec):
    if spec.applicability == Applicability.NOT_APPLICABLE:
        return None
    if spec.applicability == Applicability.UNKNOWN:
        return TaskStatus.NEEDS_REVIEW, ReviewReason.CONDITION_UNKNOWN
    if spec.due_on is None:
        return TaskStatus.NEEDS_REVIEW, ReviewReason.DUE_RULE_UNKNOWN
    return TaskStatus.PENDING, None


def is_allowed(frm, to, *, human, hold_from):
    frm, to = TaskStatus(frm), TaskStatus(to)
    if frm == to:
        return False
    if to in (TaskStatus.NEEDS_REVIEW, TaskStatus.BLOCKED):
        return frm != TaskStatus.COMPLETED or to == TaskStatus.NEEDS_REVIEW
    if frm == TaskStatus.PENDING and to == TaskStatus.IN_PROGRESS:
        return True
    if not human and (frm, to) in ((TaskStatus.IN_PROGRESS, TaskStatus.EVIDENCE_FOUND), (TaskStatus.EVIDENCE_FOUND, TaskStatus.COMPLETED)):
        return True
    return human and frm in (TaskStatus.NEEDS_REVIEW, TaskStatus.BLOCKED) and to == (hold_from or TaskStatus.PENDING) and to != TaskStatus.COMPLETED


def create_tasks(session, *, tenant_id, case_id, specs, now):
    specs = list(specs)
    if len({s.template_id for s in specs}) != len(specs):
        raise ValueError('duplicate template')
    result = []
    for spec in specs:
        state = initial_state(spec)
        if state is None:
            continue
        task = session.scalar(select(TaskInstance).where(TaskInstance.case_id == case_id, TaskInstance.template_id == spec.template_id, TaskInstance.policy_version == spec.policy_version, TaskInstance.tenant_id == tenant_id))
        if task is None:
            status, reason = state
            task = TaskInstance(id=str(uuid4()), tenant_id=tenant_id, case_id=case_id, template_id=spec.template_id, policy_version=spec.policy_version, status=status.value, due_on=spec.due_on, review_reason=reason.value if reason else None, updated_at=now)
            session.add(task)
            session.flush()
        result.append(task)
    return result


def transition(session, *, tenant_id, task_id, from_status, to_status, actor, now, reason=None, completed_at=None):
    frm, to = TaskStatus(from_status), TaskStatus(to_status)
    task = session.scalar(select(TaskInstance).where(TaskInstance.tenant_id == tenant_id, TaskInstance.id == task_id))
    if task is None:
        raise TaskNotFound()
    if task.status == to.value:
        return task
    if task.status != frm.value:
        raise TransitionConflict()
    if not is_allowed(frm, to, human=actor.role != 'SYSTEM', hold_from=task.hold_from_status) or (task.due_on is None and to not in (TaskStatus.NEEDS_REVIEW, TaskStatus.BLOCKED)) or (to == TaskStatus.COMPLETED and completed_at is None):
        raise TransitionRejected()
    hold = to in (TaskStatus.NEEDS_REVIEW, TaskStatus.BLOCKED)
    selected_reason = ReviewReason(reason or ReviewReason.MANUAL) if hold else None
    hold_from = task.hold_from_status if frm in (TaskStatus.NEEDS_REVIEW, TaskStatus.BLOCKED) else frm.value
    values = dict(status=to.value, updated_at=now, hold_from_status=hold_from if hold else None, review_reason=selected_reason.value if selected_reason else None)
    if to == TaskStatus.COMPLETED:
        values['completed_at'] = completed_at
    result = session.execute(update(TaskInstance).where(TaskInstance.id == task_id, TaskInstance.tenant_id == tenant_id, TaskInstance.status == frm.value).values(**values))
    if result.rowcount != 1:
        raise TransitionConflict()
    record = TaskTransitionRecord(tenant_id=task.tenant_id, case_id=task.case_id, task_id=task.id, template_id=task.template_id, policy_version=task.policy_version, from_status=frm, to_status=to, review_reason=selected_reason, completed_at=completed_at if to == TaskStatus.COMPLETED else None, actor=actor.subject_id, actor_role=actor.role, occurred_at=now)
    digest = hashlib.sha256(json.dumps(record.model_dump(mode='json'), sort_keys=True).encode()).hexdigest()
    session.add(AuditRecord(id=str(uuid4()), tenant_id=tenant_id, case_id=task.case_id, actor=actor.subject_id, actor_role=actor.role, payload_hash=digest, from_status=frm.value, to_status=to.value, policy_version=task.policy_version, target_type='task_instance', target_id=task.id))
    session.flush()
    session.refresh(task)
    return task


def task_view(task):
    return {'id': task.template_id, 'task_id': task.id, 'status': task.status, 'due_on': task.due_on.isoformat() if task.due_on else None, 'review_reason': task.review_reason, 'policy_version': task.policy_version}
