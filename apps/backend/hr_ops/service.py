import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .contracts import HireConfirmedEvent
from .persistence import HandoffEvent, OnboardingCase, Outbox, AuditRecord, CaseAccess, TaskInstance
from .auth import Principal, Role
from .tasks import TaskSpec, Applicability, create_tasks, task_view

POLICY_VERSION = "g1-provisional"

class Conflict(Exception):
    pass

def confirm(factory, event: HireConfirmedEvent, principal: Principal) -> dict:
    """인증 계층이 확인한 액터의 승인을 원자적으로 저장한다."""
    payload = event.model_dump(mode="json")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    event_id = str(event.event_id)
    try:
        with factory.begin() as session:
            previous = session.get(HandoffEvent, event_id)
            if previous:
                if previous.tenant_id != principal.tenant_id or previous.payload_hash != digest:
                    raise Conflict("event payload changed")
                case = session.scalar(select(OnboardingCase).where(OnboardingCase.event_id == event_id))
                return view(session, case)
            existing = session.scalar(select(OnboardingCase).where(OnboardingCase.candidate_id == event.candidate_id))
            if existing:
                raise Conflict("candidate already has onboarding; review required")
            case_id = str(uuid4())
            session.add(HandoffEvent(tenant_id=principal.tenant_id, id=event_id, payload_hash=digest, payload=payload))
            session.flush()
            case = OnboardingCase(tenant_id=principal.tenant_id, id=case_id, candidate_id=event.candidate_id,
                employee_id=event.employee_id, event_id=event_id)
            session.add(case)
            session.flush()
            create_tasks(session, tenant_id=principal.tenant_id, case_id=case_id, specs=[TaskSpec(f"ON-{i:02}", POLICY_VERSION, Applicability.APPLIES, None) for i in range(1, 4)], now=datetime.now(timezone.utc))
            action_type = "mock-preparation-request"
            session.add(Outbox(tenant_id=principal.tenant_id, id=str(uuid4()), case_id=case_id,
                action_type=action_type, idempotency_key=f"{case_id}:{action_type}", created_at=datetime.now(timezone.utc)))
            session.add(AuditRecord(tenant_id=principal.tenant_id, id=str(uuid4()), case_id=case_id, actor=principal.subject_id, actor_role=principal.role, payload_hash=digest))
            for subject, role in ((event.leader_id, Role.LEADER), (event.buddy_id, Role.BUDDY)):
                if subject:
                    session.add(CaseAccess(id=str(uuid4()), tenant_id=principal.tenant_id, case_id=case_id, subject_id=subject, role=role))
            session.flush()
            return view(session, case)
    except IntegrityError as exc:
        # A simultaneous identical delivery may lose the unique-key race.
        # Retry from a fresh transaction so only identical payloads are replayed.
        with factory() as session:
            previous = session.get(HandoffEvent, event_id)
            case = session.scalar(select(OnboardingCase).where(OnboardingCase.event_id == event_id))
            if previous and case and previous.tenant_id == principal.tenant_id and previous.payload_hash == digest:
                return view(session, case)
        raise Conflict("unique constraint conflict; review required") from exc

def view(session, case: OnboardingCase) -> dict:
    outbox = session.scalar(select(Outbox).where(Outbox.case_id == case.id))
    return {"id": case.id, "candidate_id": case.candidate_id, "employee_id": case.employee_id,
        "tasks": [task_view(t) for t in session.scalars(select(TaskInstance).where(TaskInstance.tenant_id == case.tenant_id, TaskInstance.case_id == case.id).order_by(TaskInstance.template_id))], "execution_status": outbox.status if outbox else "pending",
        "adapter_mode": "mock"}

def scoped_cases(principal: Principal):
    query = select(OnboardingCase).where(OnboardingCase.tenant_id == principal.tenant_id)
    if principal.role != Role.HR:
        query = query.join(CaseAccess, CaseAccess.case_id == OnboardingCase.id).where(
            CaseAccess.tenant_id == principal.tenant_id, CaseAccess.subject_id == principal.subject_id,
            CaseAccess.role == principal.role)
    return query
